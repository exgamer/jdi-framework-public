<?php

declare(strict_types=1);

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

/**
 * Мягкое удаление тарифов: удалённый остаётся строкой для истории расчётов, чтения его не видят. Откат удаляет колонку —
 * удалённые тарифы снова видны; откатывать, только если удалённых нет или это принято.
 */
return new class () extends Migration {
    private string $tableName = 'billing.tariffs';

    public function up(): void
    {
        Schema::table($this->tableName, function (Blueprint $table) {
            $table->timestampTz('deleted_at')->nullable()->comment('Когда удалён; null — не удалён');
        });
    }

    public function down(): void
    {
        Schema::table($this->tableName, function (Blueprint $table) {
            $table->dropColumn('deleted_at');
        });
    }
};
