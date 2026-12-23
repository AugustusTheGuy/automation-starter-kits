// Local judge: runs each solution binary against testdata/<problem>/*.in and
// compares its stdout with the matching *.out (token-wise, so trailing whitespace
// and line endings do not matter). Exit code 0 only if every case passes.
//
// Usage: puzzle_judge <testdata-dir> <binary-dir>
#include <algorithm>
#include <chrono>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

#ifndef _WIN32
#include <sys/wait.h>
#endif

namespace fs = std::filesystem;

static std::vector<std::string> tokens(const fs::path& p) {
    std::ifstream f(p);
    std::vector<std::string> out;
    std::string t;
    while (f >> t) out.push_back(t);
    return out;
}

// RAII temp file removed on destruction.
struct TempFile {
    fs::path path;
    explicit TempFile(fs::path p) : path(std::move(p)) {}
    TempFile(const TempFile&) = delete;
    TempFile& operator=(const TempFile&) = delete;
    ~TempFile() {
        std::error_code ec;
        fs::remove(path, ec);
    }
};

int main(int argc, char** argv) {
    if (argc != 3) {
        std::cerr << "usage: puzzle_judge <testdata-dir> <binary-dir>\n";
        return 2;
    }
    fs::path data = argv[1], bin = argv[2];
    if (!fs::is_directory(data)) {
        std::cerr << "no such testdata dir: " << data << '\n';
        return 2;
    }
    std::vector<fs::path> problems;
    for (const auto& e : fs::directory_iterator(data))
        if (e.is_directory()) problems.push_back(e.path());
    std::sort(problems.begin(), problems.end());

    int passed = 0, failed = 0;
    for (const auto& prob : problems) {
        std::string name = prob.filename().string();
        fs::path exe = bin / name;
#ifdef _WIN32
        exe += ".exe";
#endif
        std::vector<fs::path> inputs;
        for (const auto& e : fs::directory_iterator(prob))
            if (e.path().extension() == ".in") inputs.push_back(e.path());
        std::sort(inputs.begin(), inputs.end());
        for (const auto& in : inputs) {
            fs::path expected = in;
            expected.replace_extension(".out");
            std::string label = name + "/" + in.filename().string();
            if (!fs::exists(exe) || !fs::exists(expected)) {
                std::cout << "[FAIL] " << label << ": missing " << (!fs::exists(exe) ? "binary" : "expected output") << '\n';
                ++failed;
                continue;
            }
            TempFile tmp(fs::temp_directory_path() / ("puzzle_judge_" + name + "_" + in.stem().string() + ".txt"));
            // timeout guards against infinite loops; paths here contain no shell metacharacters.
            std::string cmd = "timeout 20 \"" + exe.string() + "\" < \"" + in.string() + "\" > \"" + tmp.path.string() + "\" 2>/dev/null";
            auto t0 = std::chrono::steady_clock::now();
            int rc = std::system(cmd.c_str());
            double ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
#ifndef _WIN32
            int code = WIFEXITED(rc) ? WEXITSTATUS(rc) : -1;
#else
            int code = rc;
#endif
            if (code != 0) {
                std::cout << "[FAIL] " << label << ": exit code " << code << (code == 124 ? " (timeout)" : "") << '\n';
                ++failed;
                continue;
            }
            auto got = tokens(tmp.path), want = tokens(expected);
            if (got == want) {
                std::cout << "[ OK ] " << label << " (" << static_cast<long long>(ms) << " ms)\n";
                ++passed;
            } else {
                std::cout << "[FAIL] " << label << ": wrong answer; expected " << want.size() << " tokens, got " << got.size();
                for (std::size_t i = 0; i < std::min(got.size(), want.size()); ++i)
                    if (got[i] != want[i]) {
                        std::cout << "; first difference at token " << i + 1 << ": expected '" << want[i] << "', got '" << got[i] << "'";
                        break;
                    }
                std::cout << '\n';
                ++failed;
            }
        }
    }
    std::cout << "judge: " << passed << " passed, " << failed << " failed\n";
    return failed == 0 && passed > 0 ? 0 : 1;
}
