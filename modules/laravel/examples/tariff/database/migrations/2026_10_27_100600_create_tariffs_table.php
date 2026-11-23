<?php

declare(strict_types=1);

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;

/**
 * Тарифы партнёров. Откат удаляет таблицу вместе с данными — только если потеря принята.
 */
return new class () extends Migration {
    private string $tableName = 'billing.tariffs';

    public function up(): void
    {
        Schema::create($this->tableName, function (Blueprint $table) {
            $table->bigIncrements('id');
            $table->unsignedBigInteger('partner_id');
            $table->string('name')->comment('Название тарифа');
            $table->char('currency', 3)->comment('Валюта партнёра (ISO 4217)');
            $table->integer('grace_minutes')->default(0)->comment('Доп. время на выезд после оплаты, минуты; 0 — отключено');
            $table->bigInteger('price')->comment('Цена часа в минимальных единицах валюты');
            $table->boolean('is_default')->default(false)->comment('Тариф по умолчанию у партнёра, у партнёра он один');
            $table->boolean('is_active')->default(true)->comment('Применяется к новым стоянкам');
            $table->timestampTz('created_at')->default(DB::raw('CURRENT_TIMESTAMP'));
            $table->timestampTz('updated_at')->nullable();

            // Список тарифов партнёра, новые первыми
            $table->index(['partner_id', 'id']);

            // Партнёр с тарифами не удаляется: тарифы нужны истории расчётов
            $table->foreign('partner_id')
                ->references('id')
                ->on('identity.partners')
                ->onUpdate('restrict')
                ->onDelete('restrict');
        });

        DB::statement("ALTER TABLE {$this->tableName} ADD CONSTRAINT tariffs_grace_minutes_check CHECK (grace_minutes BETWEEN 0 AND 1440)");
        DB::statement("ALTER TABLE {$this->tableName} ADD CONSTRAINT tariffs_price_check CHECK (price > 0)");
        // Один тариф по умолчанию на партнёра: защита от параллельной смены
        DB::statement("CREATE UNIQUE INDEX tariffs_partner_id_default_unique ON {$this->tableName} (partner_id) WHERE is_default");
    }

    public function down(): void
    {
        Schema::dropIfExists($this->tableName);
    }
};
