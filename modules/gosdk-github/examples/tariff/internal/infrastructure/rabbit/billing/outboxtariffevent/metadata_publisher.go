package outboxtariffevent

import "context"

// metadataPublisher Публикация с метаданными, ограниченная ctx (отправка и подтверждение брокера)
type metadataPublisher interface {
	PublishWithMetaDataCtx(ctx context.Context, topic string, meta map[string]string, payload any) error
}
