<?php

namespace App\Http\Controllers\Api\V5;

use App\Http\Controllers\Controller;
use App\Services\AiService;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;

class AdvancedRagController extends Controller
{
    public function search(Request $request, AiService $aiService): JsonResponse
    {
        $request->validate(['message' => 'required|string|max:2000']);
        try {
            $result = $aiService->advancedRagSearch($request->input('message'));
        } catch (\RuntimeException $e) {
            return response()->json(['error' => $e->getMessage()], 503);
        }
        return response()->json($result);
    }
}
