<?php

declare(strict_types=1);

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class () extends Migration {
    private string $tableName = 'identity.admin_partners';

    public function up(): void
    {
        Schema::create($this->tableName, function (Blueprint $table) {
            $table->unsignedBigInteger('admin_id');
            $table->unsignedBigInteger('partner_id')->comment('Партнёр, чьи данные администратор видит и меняет');

            $table->primary(['admin_id', 'partner_id']);

            // Доступ — часть записи администратора и партнёра: удаляется вместе с любым из них
            $table->foreign('admin_id')
                ->references('id')
                ->on('identity.admins')
                ->onUpdate('restrict')
                ->onDelete('cascade');
            $table->foreign('partner_id')
                ->references('id')
                ->on('identity.partners')
                ->onUpdate('restrict')
                ->onDelete('cascade');
        });
    }

    public function down(): void
    {
        Schema::dropIfExists($this->tableName);
    }
};
