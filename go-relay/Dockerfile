# Build a static binary, then run it on distroless as a non-root user.
FROM golang:1.27-alpine AS build
WORKDIR /src
COPY go.mod ./
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/go-relay .

FROM gcr.io/distroless/static-debian12:nonroot
WORKDIR /data
COPY --from=build /out/go-relay /usr/local/bin/go-relay
ENV PORT=8080 OUT_SHEET=/data/runs.jsonl KILL_FILE=/data/KILL
EXPOSE 8080
USER nonroot:nonroot
ENTRYPOINT ["/usr/local/bin/go-relay"]
