package healthcheck

import "time"

// statusOK Состояние в ответе пробы, когда сервис отвечает
const statusOK = "ok"

// probeTimeout Предел одной проверки зависимости: зависшая БД не держит пробу дольше
const probeTimeout = 2 * time.Second
