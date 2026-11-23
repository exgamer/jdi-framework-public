<?php

declare(strict_types=1);

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;

/**
 * Ставки НДС. Откат удаляет таблицу вместе с данными — только если потеря принята.
 */
return new class () extends Migration {
    private string $tableName = 'billing.vat_rates';

    public function up(): void
    {
        Schema::create($this->tableName, function (Blueprint $table) {
            $table->bigIncrements('id');
            $table->string('name')->comment('Название ставки');
            $table->integer('percent')->comment('Ставка в целых процентах');
            $table->timestampTz('created_at')->default(DB::raw('CURRENT_TIMESTAMP'));
            $table->timestampTz('updated_at')->nullable();
        });

        DB::statement("ALTER TABLE {$this->tableName} ADD CONSTRAINT vat_rates_percent_check CHECK (percent BETWEEN 0 AND 100)");
    }

    public function down(): void
    {
        Schema::dropIfExists($this->tableName);
    }
};
