<?php

declare(strict_types=1);

use Illuminate\Database\Migrations\Migration;
use Illuminate\Support\Facades\DB;

/**
 * Схема billing: тарифы партнёров.
 */
return new class () extends Migration {
    private string $schemaName = 'billing';

    public function up(): void
    {
        DB::statement("CREATE SCHEMA IF NOT EXISTS {$this->schemaName}");
    }

    public function down(): void
    {
        DB::statement("DROP SCHEMA IF EXISTS {$this->schemaName}");
    }
};
