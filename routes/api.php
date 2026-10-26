<?php

use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Route;

/*
|--------------------------------------------------------------------------
| API Routes — AI Agent 学习项目
|--------------------------------------------------------------------------
|
| 项目索引（Python AI 服务路由前缀）：
|
|   项目 1: AI 商品客服        /api/v1/products/*  →  Python /p01/*
|   项目 2: Tool Calling Agent /api/v2/*           →  Python /p02/*
|   项目 3: AI 搜索引擎(RAG)   /api/v3/*           →  Python /p03/*
|   项目 4: 售后 Agent (HITL)  /api/v4/*           →  Python /p04/*
|   项目 5: 高级RAG+Agentic    /api/v5/*           →  Python /p05/*
|   项目 6: Text-to-SQL        /api/v6/*           →  Python /p06/*
|   项目 7: AI代码分析器        /api/v7/*           →  Python /p07/*
|   项目 8: MCP+运维Agent      /api/v8/*           →  Python /p08/*
|   项目 9: Multi-Agent平台    /api/v9/*           →  Python /p09/*
|
| 每个项目的路由在对应区块内添加，保持清晰。
|
*/

// 健康检查 - 验证所有基础组件状态
Route::get('/health', function () {
    $checks = [];

    // 数据库检查
    try {
        DB::connection()->getPdo();
        $checks['database'] = 'ok';
    } catch (\Exception $e) {
        $checks['database'] = 'fail: ' . $e->getMessage();
    }

    // Redis 检查
    if (!class_exists(\Redis::class)) {
        $checks['redis'] = 'not_installed (phpredis extension missing)';
    } else {
        try {
            $redis = new \Redis();
            $redis->connect(config('database.redis.default.host'), config('database.redis.default.port'));
            $redis->ping();
            $checks['redis'] = 'ok';
        } catch (\Exception $e) {
            $checks['redis'] = 'fail: ' . $e->getMessage();
        }
    }

    return response()->json([
        'status' => 'ok',
        'app' => config('app.name'),
        'version' => '0.1.0',
        'php' => PHP_VERSION,
        'laravel' => app()->version(),
        'checks' => $checks,
    ]);
});

// ─── 项目 1: AI 商品客服 ────────────────────────────────
Route::prefix('v1/products')->group(function () {
    Route::post('/search', [\App\Http\Controllers\Api\V1\ProductSearchController::class, 'search']);
});

// ─── 项目 2: AI 商品搜索 Agent ───────────────────────────
Route::prefix('v2')->group(function () {
    Route::post('/chat', [\App\Http\Controllers\Api\V2\AgentChatController::class, 'chat']);
});

// ─── 项目 3: AI 搜索引擎 (RAG) ──────────────────────────
Route::prefix('v3')->group(function () {
    Route::post('/search', [\App\Http\Controllers\Api\V3\RagSearchController::class, 'search']);
});

// ─── 项目 4: 售后 Agent (HITL) ─────────────────────────
Route::prefix('v4')->group(function () {
    Route::post('/chat', [\App\Http\Controllers\Api\V4\HitlAgentController::class, 'chat']);
    Route::post('/approve', [\App\Http\Controllers\Api\V4\HitlAgentController::class, 'approve']);
});

// ─── 项目 5: 高级 RAG + Agentic Search ───────────────────
Route::prefix('v5')->group(function () {
    Route::post('/search', [\App\Http\Controllers\Api\V5\AdvancedRagController::class, 'search']);
});

// ─── 项目 7: AI 代码分析器 (Streaming) ─────────────────────
Route::prefix('v7')->group(function () {
    Route::post('/review', [\App\Http\Controllers\Api\V7\CodeAnalyzerController::class, 'review']);
});

// ─── 项目 8: MCP + SRE Agent ────────────────────────────────
Route::prefix('v8')->group(function () {
    Route::post('/diagnose', [\App\Http\Controllers\Api\V8\SreAgentController::class, 'diagnose']);
    Route::post('/confirm', [\App\Http\Controllers\Api\V8\SreAgentController::class, 'confirm']);
});

// ─── 项目 9: Multi-Agent 综合平台 ─────────────────────────────
Route::prefix('v9')->group(function () {
    Route::post('/chat', [\App\Http\Controllers\Api\V9\MultiAgentController::class, 'chat']);
});
