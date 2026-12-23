// Local judge. For every directory <testdata>/<problem>/ it runs <binaries>/<problem> and checks:
//   *.in   the program exits 0 and its stdout matches the sibling *.out, token by token
//          (so trailing whitespace and line endings do not matter)
//   *.bad  malformed input: the program must reject it with exit code 2
// Each run has a wall-clock limit. The exit code is 0 only if every case passes.
//
// Usage: puzzle_judge <testdata-dir> <binary-dir> [time-limit-seconds]
//
// Programs are started with fork/exec rather than a shell, so paths need no quoting and no
// external `timeout` command is required. POSIX only (Linux, macOS, WSL).
#include <fcntl.h>
#include <signal.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

#include <algorithm>
#include <cerrno>
#include <charconv>
#include <chrono>
#include <cstddef>
#include <cstdio>
#include <exception>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <memory>
#include <optional>
#include <sstream>
#include <string>
#include <string_view>
#include <system_error>
#include <thread>
#include <vector>

namespace fs = std::filesystem;
using Clock = std::chrono::steady_clock;

namespace {

constexpr int REJECTED_INPUT = 2;    // what the solutions return for malformed input
constexpr int EXEC_FAILED = 127;     // same convention as a shell

struct FileCloser {
    void operator()(std::FILE* f) const noexcept { std::fclose(f); }
};
using File = std::unique_ptr<std::FILE, FileCloser>;

// Anonymous temporary file: already unlinked, so parallel judges cannot collide and nothing is left behind.
File capture_file() {
    File f(std::tmpfile());
    if (!f) throw std::system_error(errno, std::generic_category(), "tmpfile");
    return f;
}

std::string contents(std::FILE* f) {
    std::string text;
    std::rewind(f);
    char block[4096];
    for (std::size_t n = 0; (n = std::fread(block, 1, sizeof block, f)) > 0;) text.append(block, n);
    return text;
}

struct Outcome {
    bool timed_out = false;
    int signal = 0;      // non-zero if the program was killed by a signal
    int exit_code = 0;   // valid if neither of the above
    long long ms = 0;
    std::string out, err;

    std::string status() const {
        if (timed_out) return "time limit exceeded";
        if (signal != 0) return "killed by signal " + std::to_string(signal);
        return "exit code " + std::to_string(exit_code);
    }
    bool exited_with(int code) const { return !timed_out && signal == 0 && exit_code == code; }
};

// Runs in the child between fork and exec: only async-signal-safe calls are allowed here.
[[noreturn]] void exec_child(const char* exe, const char* input, int out_fd, int err_fd) {
    const int in_fd = ::open(input, O_RDONLY);
    if (in_fd < 0 || ::dup2(in_fd, STDIN_FILENO) < 0 || ::dup2(out_fd, STDOUT_FILENO) < 0 ||
        ::dup2(err_fd, STDERR_FILENO) < 0)
        ::_exit(EXEC_FAILED);
    ::execl(exe, exe, static_cast<char*>(nullptr));
    ::_exit(EXEC_FAILED);
}

Outcome run(const fs::path& exe, const fs::path& input, std::chrono::seconds limit) {
    const File out = capture_file(), err = capture_file();
    const int out_fd = ::fileno(out.get()), err_fd = ::fileno(err.get());
    const auto begin = Clock::now();
    const pid_t pid = ::fork();
    if (pid < 0) throw std::system_error(errno, std::generic_category(), "fork");
    if (pid == 0) exec_child(exe.c_str(), input.c_str(), out_fd, err_fd);

    Outcome result;
    int status = 0;
    for (auto pause = std::chrono::microseconds(200);;) {
        const pid_t done = ::waitpid(pid, &status, result.timed_out ? 0 : WNOHANG);
        if (done == pid) break;
        if (done < 0 && errno != EINTR) throw std::system_error(errno, std::generic_category(), "waitpid");
        if (done == 0) {
            if (Clock::now() - begin >= limit) {
                result.timed_out = true;
                ::kill(pid, SIGKILL);  // the next, blocking waitpid reaps it
            } else {
                std::this_thread::sleep_for(pause);
                pause = std::min(pause * 2, std::chrono::microseconds(5000));
            }
        }
    }
    result.ms = std::chrono::duration_cast<std::chrono::milliseconds>(Clock::now() - begin).count();
    if (WIFSIGNALED(status)) result.signal = WTERMSIG(status);
    else result.exit_code = WEXITSTATUS(status);
    result.out = contents(out.get());
    result.err = contents(err.get());
    return result;
}

std::vector<std::string> tokens(std::istream& in) {
    std::vector<std::string> out;
    for (std::string t; in >> t;) out.push_back(t);
    return out;
}

// Returns std::nullopt if the outputs match, else a description of the first difference.
std::optional<std::string> difference(const std::vector<std::string>& want, const std::vector<std::string>& got) {
    const auto [w, g] = std::mismatch(want.begin(), want.end(), got.begin(), got.end());
    if (w == want.end() && g == got.end()) return std::nullopt;
    std::ostringstream msg;
    msg << "wrong answer at token " << (w - want.begin()) + 1 << ": expected "
        << (w == want.end() ? "end of output" : "'" + *w + "'") << ", got "
        << (g == got.end() ? "end of output" : "'" + *g + "'");
    return msg.str();
}

// Returns std::nullopt on success, else the reason for the failure.
std::optional<std::string> check(const fs::path& input, const Outcome& result) {
    if (input.extension() == ".bad") {
        if (result.exited_with(REJECTED_INPUT)) return std::nullopt;
        return "malformed input was not rejected with exit code 2: " + result.status();
    }
    if (!result.exited_with(0)) return result.status();
    std::ifstream expected(fs::path(input).replace_extension(".out"));
    if (!expected) return "cannot read the expected output";
    std::istringstream actual(result.out);
    return difference(tokens(expected), tokens(actual));
}

std::vector<fs::path> sorted_entries(const fs::path& dir) {
    std::vector<fs::path> entries;
    for (const auto& e : fs::directory_iterator(dir)) entries.push_back(e.path());
    std::sort(entries.begin(), entries.end());
    return entries;
}

int judge(const fs::path& data, const fs::path& binaries, std::chrono::seconds limit) {
    int passed = 0, failed = 0;
    const auto report = [&](const std::string& label, const std::optional<std::string>& failure, const std::string& note) {
        ++(failure ? failed : passed);
        std::cout << (failure ? "[FAIL] " : "[ OK ] ") << label << (failure ? ": " + *failure : note) << '\n';
    };
    for (const fs::path& problem : sorted_entries(data)) {
        if (!fs::is_directory(problem)) continue;
        const std::string name = problem.filename().string();
        const fs::path exe = binaries / name;
        if (!fs::is_regular_file(exe)) {
            report(name, "no such program: " + exe.string(), "");
            continue;
        }
        int cases = 0;
        for (const fs::path& input : sorted_entries(problem)) {
            if (input.extension() != ".in" && input.extension() != ".bad") continue;
            ++cases;
            const Outcome result = run(exe, input, limit);
            const auto failure = check(input, result);
            report(name + "/" + input.filename().string(), failure, " (" + std::to_string(result.ms) + " ms)");
            if (failure && !result.err.empty()) std::cout << "       stderr: " << result.err.substr(0, 2000) << '\n';
        }
        if (cases == 0) report(name, "no test cases", "");
    }
    std::cout << "judge: " << passed << " passed, " << failed << " failed\n";
    return failed == 0 && passed > 0 ? 0 : 1;
}

std::optional<int> positive_int(std::string_view text) {
    int value = 0;
    const auto [end, ec] = std::from_chars(text.data(), text.data() + text.size(), value);
    if (ec != std::errc{} || end != text.data() + text.size() || value < 1) return std::nullopt;
    return value;
}

}  // namespace

int main(int argc, char** argv) {
    const std::optional<int> limit = argc == 4 ? positive_int(argv[3]) : 20;
    if (argc < 3 || argc > 4 || !limit) {
        std::cerr << "usage: puzzle_judge <testdata-dir> <binary-dir> [time-limit-seconds]\n";
        return 2;
    }
    try {
        return judge(argv[1], argv[2], std::chrono::seconds(*limit));
    } catch (const std::exception& ex) {
        std::cerr << "judge error: " << ex.what() << '\n';
        return 2;
    }
}
