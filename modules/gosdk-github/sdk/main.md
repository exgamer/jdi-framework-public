# main.go — application entry point

Location: project root, `main.go`.

Contains only:
1. Swagger annotations (`@title`, `@version`, `@description`, `@host`, `@BasePath`)
2. App initialization via `app.NewApp()`
3. Start via `appInstance.RunAll()` and `appInstance.WaitForShutdown()`; core ≥ v1.3.0 — its error (an emergency stop: `Fail`, init error, a stop hook error or panic, the 25 s limit) — `os.Exit(1)`, otherwise the orchestrator sees exit 0 after a failure

No business logic or configuration: app assembly — `internal/app/app.go` (`app.md`), configuration — `config.go` of the owning modules.

## Template

```go
package main

import (
	"log"
	"os"

	"github.com/.../internal/app"
)

// @title        Service Name (API)
// @version      1.0
// @description  Service description
// @host         0.0.0.0:8090
// @BasePath     /
func main() {
	appInstance, err := app.NewApp()
	if err != nil {
		log.Fatal(err)
	}

	err = appInstance.RunAll()
	if err != nil {
		log.Fatal(err)
	}

	if err := appInstance.WaitForShutdown(); err != nil {
		log.Printf("application stopped with error: %v", err)
		os.Exit(1)
	}
}
```
