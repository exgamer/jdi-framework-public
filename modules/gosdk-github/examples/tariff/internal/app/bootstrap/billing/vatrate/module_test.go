package vatrate

import (
	"testing"

	"github.com/exgamer/gosdk-core/pkg/app"
	"github.com/exgamer/gosdk-core/pkg/di"
	"github.com/stretchr/testify/assert"
)

// TestModule_Init_WithoutKernelsFails Без ядра Postgres в DI модуль не стартует ошибкой, а не паникой
func TestModule_Init_WithoutKernelsFails(t *testing.T) {
	err := (&Module{}).Init(&app.App{Container: di.NewContainer()})

	assert.Error(t, err)
}
