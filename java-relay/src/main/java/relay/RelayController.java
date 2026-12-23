package relay;

import jakarta.servlet.http.HttpServletRequest;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;
import tools.jackson.core.JacksonException;
import tools.jackson.databind.DeserializationFeature;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
import tools.jackson.databind.node.ObjectNode;

@RestController
public class RelayController {
    static final int MAX_BODY = 1_000_000;
    // {"a":1}{"b":2} is not one JSON object, so anything after the first value is an error.
    private final JsonMapper mapper =
            JsonMapper.builder().enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS).build();
    private final Path out;
    private final Path kill;
    private final String token;

    public RelayController(
            @Value("${relay.out}") String out,
            @Value("${relay.kill}") String kill,
            @Value("${relay.token:}") String token) {
        this.out = Path.of(out);
        this.kill = Path.of(kill);
        this.token = token == null ? "" : token.trim();
    }

    @GetMapping({"/", "/health"})
    public ResponseEntity<Map<String, Object>> health() {
        if (Files.exists(kill)) return killed();
        return ResponseEntity.ok(Map.of("ok", true));
    }

    @PostMapping("/")
    public ResponseEntity<Map<String, Object>> post(HttpServletRequest request) {
        if (Files.exists(kill)) return killed();
        if (!writeAllowed(request)) return error(401, "unauthorized");
        if (request.getContentLengthLong() > MAX_BODY) return error(413, "body too large");
        try {
            // Read the stream itself: a chunked request has a body but no Content-Length.
            byte[] raw = request.getInputStream().readNBytes(MAX_BODY + 1);
            if (raw.length > MAX_BODY) return error(413, "body too large");
            JsonNode node = mapper.readTree(raw.length == 0 ? "{}".getBytes(StandardCharsets.UTF_8) : raw);
            if (!(node instanceof ObjectNode obj)) return error(400, "json object required");
            JsonNode text = obj.get("text");
            String echo = text == null || text.isNull() ? "" : text.isValueNode() ? text.asString() : text.toString();
            // Cut by code point so that a surrogate pair is never split.
            if (echo.codePointCount(0, echo.length()) > 200) echo = echo.substring(0, echo.offsetByCodePoints(0, 200));
            Map<String, Object> row = new LinkedHashMap<>();
            row.put("ok", true);
            row.put("echo", echo);
            append(row);
            return ResponseEntity.ok(row);
        } catch (JacksonException e) {
            return error(400, "invalid json");
        } catch (Exception e) {
            Map<String, Object> row = new LinkedHashMap<>();
            row.put("ok", false);
            row.put("error", e.getMessage() == null ? "write failed" : e.getMessage());
            try {
                append(row);
            } catch (Exception ignored) {
                // The sheet itself could not be written.
            }
            return error(500, String.valueOf(row.get("error")));
        }
    }

    private boolean writeAllowed(HttpServletRequest request) {
        if (token.isBlank()) return true;
        String header = request.getHeader("Authorization");
        if (header == null) return false;
        byte[] expected = ("Bearer " + token).getBytes(StandardCharsets.UTF_8);
        byte[] actual = header.getBytes(StandardCharsets.UTF_8);
        return MessageDigest.isEqual(expected, actual);
    }

    private void append(Map<String, Object> row) throws java.io.IOException {
        Files.writeString(
                out,
                mapper.writeValueAsString(row) + "\n",
                StandardCharsets.UTF_8,
                StandardOpenOption.CREATE,
                StandardOpenOption.APPEND);
    }

    private static ResponseEntity<Map<String, Object>> killed() {
        return error(503, "killed");
    }

    private static ResponseEntity<Map<String, Object>> error(int code, String message) {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("ok", false);
        body.put("error", message);
        return ResponseEntity.status(code).body(body);
    }
}
