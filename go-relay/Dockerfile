# Build a static binary, then run it on distroless as a non-root user.
FROM --platform=$BUILDPLATFORM golang:1.27-alpine AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
ARG TARGETOS TARGETARCH
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH go build -trimpath -ldflags="-s -w" -o /out/go-relay .
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH go build -trimpath -ldflags="-s -w" -o /out/loadgen ./ops/loadgen

# Test traffic for the lab: docker build --target loadgen
FROM gcr.io/distroless/static-debian12:nonroot AS loadgen
COPY --from=build /out/loadgen /usr/local/bin/loadgen
USER nonroot:nonroot
ENTRYPOINT ["/usr/local/bin/loadgen"]

FROM gcr.io/distroless/static-debian12:nonroot AS relay
WORKDIR /data
COPY --from=build /out/go-relay /usr/local/bin/go-relay
ENV PORT=8080 OUT_SHEET=/data/runs.jsonl KILL_FILE=/data/KILL
EXPOSE 8080
USER nonroot:nonroot
ENTRYPOINT ["/usr/local/bin/go-relay"]
