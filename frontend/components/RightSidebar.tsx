import React, { useState } from "react";
import type { Memory, Persona, EmbeddingStatusSummary, DebugInfo } from "../lib/types";
import DebugPanel from "./DebugPanel";

interface Props {
  memories: Memory[];
  persona: Persona | null;
  embeddingStatus: EmbeddingStatusSummary | null;
  debugInfo: DebugInfo | null;
  onDeleteMemory: (id: string) => void;
  onRepairEmbeddings: () => void;
}

export default function RightSidebar({
  memories,
  persona,
  embeddingStatus,
  debugInfo,
  onDeleteMemory,
  onRepairEmbeddings,
}: Props) {
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [showDebug, setShowDebug] = useState(false);
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);

  const handleDelete = (id: string) => {
    if (confirmDeleteId === id) {
      onDeleteMemory(id);
      setConfirmDeleteId(null);
    } else {
      setConfirmDeleteId(id);
      setTimeout(() => setConfirmDeleteId(null), 3000);
    }
  };

  const sorted = [...memories].sort((a, b) => b.importance - a.importance);

  const embeddingStatusColor = (status?: string) => {
    switch (status) {
      case "success": return "bg-green-400";
      case "pending": return "bg-yellow-400 animate-pulse";
      case "failed": return "bg-red-400";
      default: return "bg-gray-500";
    }
  };

  const embeddingStatusText = (status?: string) => {
    switch (status) {
      case "success": return "已嵌入";
      case "pending": return "待嵌入";
      case "failed": return "嵌入失败";
      default: return "未知";
    }
  };

  return (
    <aside className="w-80 flex flex-col h-full border-l border-gray-800 bg-gray-950">
      {persona && persona.bio && (
        <div className="px-4 py-3 border-b border-gray-800 bg-gray-925">
          <h3 className="text-xs font-medium text-gray-400 mb-2">用户画像</h3>
          <p className="text-sm text-gray-300 leading-relaxed">{persona.bio}</p>
          {persona.expertise_areas && persona.expertise_areas.length > 0 && (
            <div className="flex flex-wrap gap-1 mt-2">
              {persona.expertise_areas.map((area, i) => (
                <span
                  key={i}
                  className="text-xs bg-blue-500/10 text-blue-400 px-2 py-0.5 rounded"
                >
                  {area}
                </span>
              ))}
            </div>
          )}
          {persona.interests && persona.interests.length > 0 && (
            <div className="flex flex-wrap gap-1 mt-1.5">
              {persona.interests.map((interest, i) => (
                <span
                  key={i}
                  className="text-xs bg-purple-500/10 text-purple-400 px-2 py-0.5 rounded"
                >
                  {interest}
                </span>
              ))}
            </div>
          )}
        </div>
      )}

      {embeddingStatus && (
        <div className="px-4 py-2.5 border-b border-gray-800">
          <div className="flex items-center justify-between mb-1.5">
            <h3 className="text-xs font-medium text-gray-400">Embedding 状态</h3>
            {embeddingStatus.failed > 0 && (
              <button
                onClick={onRepairEmbeddings}
                className="text-xs text-red-400 hover:text-red-300 underline"
              >
                修复
              </button>
            )}
          </div>
          <div className="flex items-center gap-3 text-xs">
            <span className="flex items-center gap-1">
              <span className="w-2 h-2 rounded-full bg-green-400" />
              <span className="text-gray-400">{embeddingStatus.success}</span>
            </span>
            <span className="flex items-center gap-1">
              <span className="w-2 h-2 rounded-full bg-yellow-400" />
              <span className="text-gray-400">{embeddingStatus.pending}</span>
            </span>
            <span className="flex items-center gap-1">
              <span className="w-2 h-2 rounded-full bg-red-400" />
              <span className="text-gray-400">{embeddingStatus.failed}</span>
            </span>
            <span className="text-gray-600 ml-auto">共 {embeddingStatus.total}</span>
          </div>
        </div>
      )}

      <div className="flex items-center justify-between px-4 py-3 border-b border-gray-800">
        <h3 className="text-sm font-medium text-white">
          记忆
          <span className="text-gray-500 ml-1.5 text-xs font-normal">
            {memories.length}
          </span>
        </h3>
      </div>

      <div className="flex-1 overflow-y-auto min-h-0">
        {sorted.length === 0 ? (
          <div className="flex items-center justify-center h-32 text-sm text-gray-500">
            暂无记忆
          </div>
        ) : (
          <div className="py-1">
            {sorted.map((mem) => (
              <div
                key={mem.id}
                className="group px-4 py-2.5 border-b border-gray-800/50 hover:bg-gray-900/50 transition-colors"
              >
                <div className="flex items-start justify-between gap-2">
                  <button
                    className="flex-1 text-left min-w-0"
                    onClick={() =>
                      setExpandedId(expandedId === mem.id ? null : mem.id)
                    }
                  >
                    <div className="flex items-center gap-2">
                      <span
                        className={`w-1.5 h-1.5 rounded-full flex-shrink-0 ${
                          mem.importance >= 0.7
                            ? "bg-green-400"
                            : mem.importance >= 0.4
                            ? "bg-yellow-400"
                            : "bg-gray-500"
                        }`}
                      />
                      <span className="text-sm text-gray-200 truncate">
                        {mem.title || mem.content.substring(0, 40)}
                      </span>
                    </div>
                    <div className="flex items-center gap-2 mt-1 ml-3.5">
                      <span className="text-xs text-gray-500">
                        {mem.memory_type}
                      </span>
                      <span className="text-xs text-gray-600">·</span>
                      <span className="text-xs text-gray-500">
                        {(mem.importance * 100).toFixed(0)}%
                      </span>
                      {mem.usage_count > 0 && (
                        <>
                          <span className="text-xs text-gray-600">·</span>
                          <span className="text-xs text-gray-500">
                            引用 {mem.usage_count}
                          </span>
                        </>
                      )}
                      <span className="flex items-center gap-1 ml-auto">
                        <span
                          className={`w-1.5 h-1.5 rounded-full ${embeddingStatusColor(
                            mem.embedding_status
                          )}`}
                        />
                        <span className="text-xs text-gray-600">
                          {embeddingStatusText(mem.embedding_status)}
                        </span>
                      </span>
                    </div>
                  </button>
                  <button
                    onClick={() => handleDelete(mem.id)}
                    className={`flex-shrink-0 p-1 rounded text-xs transition-all opacity-0 group-hover:opacity-100 ${
                      confirmDeleteId === mem.id
                        ? "bg-red-500/20 text-red-400 opacity-100"
                        : "text-gray-600 hover:text-red-400 hover:bg-red-500/10"
                    }`}
                    title={confirmDeleteId === mem.id ? "再次点击确认删除" : "删除"}
                  >
                    {confirmDeleteId === mem.id ? "确认" : "×"}
                  </button>
                </div>

                {expandedId === mem.id && (
                  <div className="mt-2 ml-3.5 space-y-1.5">
                    <p className="text-xs text-gray-400 leading-relaxed">
                      {mem.content}
                    </p>
                    <div className="flex items-center gap-1.5">
                      <span className="text-xs text-gray-600 bg-gray-800 px-1.5 py-0.5 rounded">
                        {mem.category}
                      </span>
                      <span className="text-xs text-gray-600">
                        置信度 {(mem.confidence * 100).toFixed(0)}%
                      </span>
                      {mem.embedding_status === "failed" && mem.embedding_last_error && (
                        <span className="text-xs text-red-400 truncate max-w-[180px]" title={mem.embedding_last_error}>
                          错误: {mem.embedding_last_error}
                        </span>
                      )}
                    </div>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {debugInfo && (
        <div className="border-t border-gray-800">
          <button
            onClick={() => setShowDebug(!showDebug)}
            className="flex items-center justify-between w-full px-4 py-2 text-xs text-gray-500 hover:text-gray-300 hover:bg-gray-900/50 transition-colors"
          >
            <span>Debug</span>
            <span>{showDebug ? "▾" : "▸"}</span>
          </button>
          {showDebug && (
            <div className="max-h-64 overflow-y-auto border-t border-gray-800/50">
              <DebugPanel debugInfo={debugInfo} />
            </div>
          )}
        </div>
      )}
    </aside>
  );
}
