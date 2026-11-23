package vatrate

import "time"

// vatRate Ставка НДС; удаление мягкое — deleted_at
type vatRate struct {
	ID        uint       `gorm:"column:id;primaryKey;autoIncrement"`
	Name      string     `gorm:"column:name"`
	Percent   uint       `gorm:"column:percent"`
	CreatedAt time.Time  `gorm:"column:created_at"`
	UpdatedAt time.Time  `gorm:"column:updated_at"`
	DeletedAt *time.Time `gorm:"column:deleted_at"`
}

func (vatRate) TableName() string {
	return "parking.vat_rates"
}
