<?php

declare(strict_types=1);

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class () extends Migration {
    private string $tableName = 'identity.admin_permissions';

    public function up(): void
    {
        Schema::create($this->tableName, function (Blueprint $table) {
            $table->unsignedBigInteger('admin_id');
            $table->string('permission')->comment('Имя права: parking.admin.tariffs.view');

            $table->primary(['admin_id', 'permission']);

            // Права — часть записи администратора: удаляются вместе с ним
            $table->foreign('admin_id')
                ->references('id')
                ->on('identity.admins')
                ->onUpdate('restrict')
                ->onDelete('cascade');
        });
    }

    public function down(): void
    {
        Schema::dropIfExists($this->tableName);
    }
};
