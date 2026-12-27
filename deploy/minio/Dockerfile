FROM golang:1.24-bookworm AS build
RUN CGO_ENABLED=0 go install github.com/minio/minio@RELEASE.2025-10-15T17-29-55Z

FROM alpine:3.22
RUN apk add --no-cache ca-certificates \
    && addgroup -S -g 10001 minio \
    && adduser -S -D -H -u 10001 -G minio minio \
    && mkdir /data \
    && chown minio:minio /data
COPY --from=build /go/bin/minio /usr/local/bin/minio

USER minio
EXPOSE 9000 9001
ENTRYPOINT ["/usr/local/bin/minio"]
