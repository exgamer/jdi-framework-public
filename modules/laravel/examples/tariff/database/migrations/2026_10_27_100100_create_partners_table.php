<?php

declare(strict_types=1);

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;

return new class () extends Migration {
    private string $tableName = 'identity.partners';

    public function up(): void
    {
        Schema::create($this->tableName, function (Blueprint $table) {
            $table->bigIncrements('id');
            $table->boolean('is_active')->default(true)->comment('Партнёр работает; отключённому новые тарифы не заводятся');
            $table->char('currency', 3)->comment('Валюта расчётов (ISO 4217)');
            $table->timestampTz('created_at')->default(DB::raw('CURRENT_TIMESTAMP'));
        });
    }

    public function down(): void
    {
        Schema::dropIfExists($this->tableName);
    }
};
