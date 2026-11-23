# Сборка: VERSION — версия релиза для healthcheck и лога при старте
FROM golang:1.27.3 AS build
ARG VERSION=dev
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -ldflags "-s -w -X example.com/parking-service/pkg/buildinfo.version=${VERSION}" -o /out/server ./cmd/server \
 && CGO_ENABLED=0 go build -trimpath -o /out/migrate ./cmd/migrate

# Запуск: без shell и пакетов, непривилегированный пользователь
FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build /out/server /out/migrate /
USER nonroot:nonroot
EXPOSE 8080
ENTRYPOINT ["/server"]
