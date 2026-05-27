"use client"

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Progress } from "@/components/ui/progress"
import { Skeleton } from "@/components/ui/skeleton"
import { Separator } from "@/components/ui/separator"
import { DebugInfo, RetrievalHit } from "@/lib/types"
import { Search, Code, Zap, Brain, Target, BarChart3, User, AlertTriangle } from "lucide-react"

interface DebugPanelProps {
  debugInfo?: DebugInfo
  isLoading?: boolean
}

export default function DebugPanel({ debugInfo, isLoading = false }: DebugPanelProps) {
  if (isLoading) {
    return (
      <Card className="h-full">
        <CardHeader className="pb-3">
          <Skeleton className="h-6 w-32" />
        </CardHeader>
        <CardContent className="space-y-4">
          <Skeleton className="h-20 w-full" />
          <Skeleton className="h-40 w-full" />
        </CardContent>
      </Card>
    )
  }

  return (
    <Card className="h-full flex flex-col">
      <CardHeader className="pb-3">
        <CardTitle className="text-lg flex items-center gap-2">
          <Code className="w-5 h-5" />
          调试面板
        </CardTitle>
      </CardHeader>
      <CardContent className="flex-1 overflow-y-auto space-y-4">
        {!debugInfo ? (
          <div className="text-center py-8 text-gray-500 dark:text-gray-400">
            <Code className="w-10 h-10 mx-auto mb-2 opacity-50" />
            <p className="text-sm">暂无调试数据</p>
            <p className="text-xs mt-1">发送消息后可查看检索详情</p>
          </div>
        ) : (
          <>
            <ContextTokensSection tokens={debugInfo.context_tokens} />

            <Separator />

            <RetrievalSummarySection debugInfo={debugInfo} />

            <Separator />

            <RetrievalHitsSection hits={debugInfo.retrieval_hits} />

            {debugInfo.persona_snapshot && (
              <>
                <Separator />
                <PersonaSection persona={debugInfo.persona_snapshot} />
              </>
            )}

            {Object.keys(debugInfo.truncation_details).length > 0 && (
              <>
                <Separator />
                <TruncationSection details={debugInfo.truncation_details} />
              </>
            )}

            <Separator />

            <ContextPreviewSection preview={debugInfo.context_preview} />
          </>
        )}
      </CardContent>
    </Card>
  )
}

function ContextTokensSection({ tokens }: { tokens: { total: number; persona: number; memories: number; working_memory: number; conversation: number } }) {
  const segments = [
    { label: "画像", value: tokens.persona, color: "bg-purple-500" },
    { label: "记忆", value: tokens.memories, color: "bg-blue-500" },
    { label: "工作记忆", value: tokens.working_memory, color: "bg-green-500" },
    { label: "对话", value: tokens.conversation, color: "bg-orange-500" },
  ]
  const total = tokens.total || 1

  return (
    <div className="space-y-3">
      <h4 className="text-sm font-medium text-gray-700 dark:text-gray-300 flex items-center gap-2">
        <BarChart3 className="w-4 h-4 text-purple-500" />
        Token 分配
      </h4>
      <div className="p-3 bg-purple-50 dark:bg-purple-900/20 rounded-lg border border-purple-200 dark:border-purple-800">
        <div className="flex justify-between text-sm mb-2">
          <span className="text-gray-600 dark:text-gray-400">总 Token:</span>
          <span className="font-medium text-gray-900 dark:text-white">{tokens.total}</span>
        </div>
        <div className="flex h-2 rounded-full overflow-hidden bg-gray-200 dark:bg-gray-700">
          {segments.map((seg) => (
            <div
              key={seg.label}
              className={`${seg.color}`}
              style={{ width: `${(seg.value / total) * 100}%` }}
              title={`${seg.label}: ${seg.value}`}
            />
          ))}
        </div>
        <div className="flex flex-wrap gap-x-3 gap-y-1 mt-2">
          {segments.map((seg) => (
            <span key={seg.label} className="text-xs text-gray-500 dark:text-gray-400 flex items-center gap-1">
              <span className={`w-2 h-2 rounded-full ${seg.color}`} />
              {seg.label}: {seg.value}
            </span>
          ))}
        </div>
      </div>
    </div>
  )
}

function RetrievalSummarySection({ debugInfo }: { debugInfo: DebugInfo }) {
  return (
    <div className="space-y-3">
      <h4 className="text-sm font-medium text-gray-700 dark:text-gray-300 flex items-center gap-2">
        <Search className="w-4 h-4 text-blue-500" />
        检索摘要
      </h4>
      <div className="p-3 bg-blue-50 dark:bg-blue-900/20 rounded-lg border border-blue-200 dark:border-blue-800">
        <div className="flex justify-between text-sm">
          <span className="text-gray-600 dark:text-gray-400">候选记忆数:</span>
          <span className="font-medium text-gray-900 dark:text-white">
            {debugInfo.total_memories_checked}
          </span>
        </div>
        <div className="flex justify-between text-sm mt-1">
          <span className="text-gray-600 dark:text-gray-400">命中记忆数:</span>
          <span className="font-medium text-gray-900 dark:text-white">
            {debugInfo.retrieval_hits.length}
          </span>
        </div>
      </div>
    </div>
  )
}

function RetrievalHitsSection({ hits }: { hits: RetrievalHit[] }) {
  if (hits.length === 0) {
    return (
      <div className="space-y-3">
        <h4 className="text-sm font-medium text-gray-700 dark:text-gray-300 flex items-center gap-2">
          <Target className="w-4 h-4 text-green-500" />
          检索到的记忆
        </h4>
        <p className="text-sm text-gray-500 dark:text-gray-400">本次查询未检索到记忆</p>
      </div>
    )
  }

  return (
    <div className="space-y-3">
      <h4 className="text-sm font-medium text-gray-700 dark:text-gray-300 flex items-center gap-2">
        <Target className="w-4 h-4 text-green-500" />
        检索到的记忆 ({hits.length})
      </h4>
      <div className="space-y-2">
        {hits.map((hit, index) => (
          <HitCard key={hit.memory_id || index} hit={hit} rank={index + 1} />
        ))}
      </div>
    </div>
  )
}

function HitCard({ hit, rank }: { hit: RetrievalHit; rank: number }) {
  return (
    <div className="p-3 rounded-lg bg-gray-50 dark:bg-gray-800 border border-gray-200 dark:border-gray-700">
      <div className="flex items-center justify-between mb-2">
        <div className="flex items-center gap-2">
          <Badge variant="outline" className="text-xs">
            #{rank}
          </Badge>
          <Badge className="bg-purple-100 text-purple-800 dark:bg-purple-900 dark:text-purple-200 text-xs">
            {hit.memory_type}
          </Badge>
        </div>
        <span className="text-xs font-mono text-blue-600 dark:text-blue-400">
          {(hit.similarity * 100).toFixed(1)}%
        </span>
      </div>
      <p className="text-sm text-gray-700 dark:text-gray-300 mb-2 line-clamp-2">
        {hit.content}
      </p>
      <div className="space-y-1">
        <div className="flex items-center gap-2">
          <span className="text-xs text-gray-500 dark:text-gray-400 w-12">综合分</span>
          <Progress value={hit.combined * 100} className="h-1.5 flex-1" />
          <span className="text-xs text-gray-500 dark:text-gray-400 w-10 text-right">{(hit.combined * 100).toFixed(0)}%</span>
        </div>
        <div className="flex items-center gap-4 text-xs text-gray-500 dark:text-gray-400">
          <span className="flex items-center gap-1">
            <Search className="w-3 h-3" />
            相似: {(hit.similarity * 100).toFixed(0)}%
          </span>
          <span className="flex items-center gap-1">
            <Brain className="w-3 h-3" />
            重要: {(hit.importance * 100).toFixed(0)}%
          </span>
          <span className="flex items-center gap-1">
            <Zap className="w-3 h-3" />
            置信: {(hit.confidence * 100).toFixed(0)}%
          </span>
          <span className="flex items-center gap-1">
            <BarChart3 className="w-3 h-3" />
            时效: {(hit.recency * 100).toFixed(0)}%
          </span>
        </div>
      </div>
    </div>
  )
}

function PersonaSection({ persona }: { persona: { summary: string; communication_style: string; interests: string[] } }) {
  return (
    <div className="space-y-3">
      <h4 className="text-sm font-medium text-gray-700 dark:text-gray-300 flex items-center gap-2">
        <User className="w-4 h-4 text-indigo-500" />
        用户画像
      </h4>
      <div className="p-3 bg-indigo-50 dark:bg-indigo-900/20 rounded-lg border border-indigo-200 dark:border-indigo-800 space-y-2">
        <div>
          <span className="text-xs text-gray-500 dark:text-gray-400">摘要:</span>
          <p className="text-sm text-gray-700 dark:text-gray-300">{persona.summary}</p>
        </div>
        <div>
          <span className="text-xs text-gray-500 dark:text-gray-400">沟通风格:</span>
          <p className="text-sm text-gray-700 dark:text-gray-300">{persona.communication_style}</p>
        </div>
        {persona.interests.length > 0 && (
          <div>
            <span className="text-xs text-gray-500 dark:text-gray-400">兴趣:</span>
            <div className="flex flex-wrap gap-1 mt-1">
              {persona.interests.map((interest, i) => (
                <Badge key={i} variant="secondary" className="text-xs">{interest}</Badge>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}

function TruncationSection({ details }: { details: Record<string, unknown> }) {
  return (
    <div className="space-y-3">
      <h4 className="text-sm font-medium text-gray-700 dark:text-gray-300 flex items-center gap-2">
        <AlertTriangle className="w-4 h-4 text-yellow-500" />
        截断信息
      </h4>
      <div className="p-3 bg-yellow-50 dark:bg-yellow-900/20 rounded-lg border border-yellow-200 dark:border-yellow-800">
        {Object.entries(details).map(([key, value]) => (
          <div key={key} className="flex justify-between text-sm">
            <span className="text-gray-600 dark:text-gray-400">{key}:</span>
            <span className="text-gray-900 dark:text-white">{String(value)}</span>
          </div>
        ))}
      </div>
    </div>
  )
}

function ContextPreviewSection({ preview }: { preview: string }) {
  return (
    <div className="space-y-3">
      <h4 className="text-sm font-medium text-gray-700 dark:text-gray-300 flex items-center gap-2">
        <Code className="w-4 h-4 text-orange-500" />
        上下文预览
      </h4>
      <div className="p-3 rounded-lg bg-gray-900 text-gray-100 font-mono text-xs overflow-x-auto max-h-60 overflow-y-auto">
        <pre className="whitespace-pre-wrap break-all">
          {preview}
        </pre>
      </div>
    </div>
  )
}
