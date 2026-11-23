<?php

declare(strict_types=1);

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;

return new class () extends Migration {
    private string $tableName = 'identity.admins';

    public function up(): void
    {
        Schema::create($this->tableName, function (Blueprint $table) {
            $table->bigIncrements('id');
            $table->jsonb('system_roles')->default(DB::raw("'[]'::jsonb"))->comment('Системные роли: super-admin');
            $table->timestampTz('revoked_at')->nullable()->comment('Доступ отозван; null — действует');
            $table->timestampTz('created_at')->default(DB::raw('CURRENT_TIMESTAMP'));
        });
    }

    public function down(): void
    {
        Schema::dropIfExists($this->tableName);
    }
};
