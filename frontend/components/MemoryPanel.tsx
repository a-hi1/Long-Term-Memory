"use client"

import { useState } from "react"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Progress } from "@/components/ui/progress"
import { Skeleton } from "@/components/ui/skeleton"
import { Memory } from "@/lib/types"
import { Brain, Star, Archive, Clock, EyeOff } from "lucide-react"

interface MemoryPanelProps {
  memories: Memory[]
  isLoading?: boolean
}

export default function MemoryPanel({ memories, isLoading = false }: MemoryPanelProps) {
  const [filter, setFilter] = useState<"all" | "active" | "pinned">("all")

  const getStatusIcon = (status: string) => {
    switch (status) {
      case "pinned":
        return <Star className="w-4 h-4 text-yellow-500" />
      case "archived":
        return <Archive className="w-4 h-4 text-gray-500" />
      case "forgotten":
        return <EyeOff className="w-4 h-4 text-red-500" />
      default:
        return <Brain className="w-4 h-4 text-purple-500" />
    }
  }

  const getStatusColor = (status: string) => {
    switch (status) {
      case "pinned":
        return "bg-yellow-100 text-yellow-800 dark:bg-yellow-900 dark:text-yellow-200"
      case "archived":
        return "bg-gray-100 text-gray-800 dark:bg-gray-800 dark:text-gray-200"
      case "forgotten":
        return "bg-red-100 text-red-800 dark:bg-red-900 dark:text-red-200"
      default:
        return "bg-purple-100 text-purple-800 dark:bg-purple-900 dark:text-purple-200"
    }
  }

  const filteredMemories = memories.filter(memory => {
    if (filter === "active") return memory.status === "active"
    if (filter === "pinned") return memory.status === "pinned"
    return true
  })

  if (isLoading) {
    return (
      <Card className="h-full">
        <CardHeader className="pb-3">
          <Skeleton className="h-6 w-32" />
        </CardHeader>
        <CardContent className="space-y-4">
          {[1, 2, 3].map(i => (
            <div key={i} className="space-y-2">
              <Skeleton className="h-4 w-3/4" />
              <Skeleton className="h-16 w-full" />
            </div>
          ))}
        </CardContent>
      </Card>
    )
  }

  return (
    <Card className="h-full flex flex-col">
      <CardHeader className="pb-3">
        <div className="flex items-center justify-between">
          <CardTitle className="text-lg flex items-center gap-2">
            <Brain className="w-5 h-5" />
            长期记忆
          </CardTitle>
          <div className="flex gap-1">
            <Badge
              variant={filter === "all" ? "default" : "secondary"}
              className="cursor-pointer text-xs"
              onClick={() => setFilter("all")}
            >
              全部
            </Badge>
            <Badge
              variant={filter === "active" ? "default" : "secondary"}
              className="cursor-pointer text-xs"
              onClick={() => setFilter("active")}
            >
              活跃
            </Badge>
            <Badge
              variant={filter === "pinned" ? "default" : "secondary"}
              className="cursor-pointer text-xs"
              onClick={() => setFilter("pinned")}
            >
              置顶
            </Badge>
          </div>
        </div>
      </CardHeader>
      <CardContent className="flex-1 overflow-y-auto space-y-3">
        {filteredMemories.length === 0 ? (
          <div className="text-center py-8 text-gray-500 dark:text-gray-400">
            <Brain className="w-10 h-10 mx-auto mb-2 opacity-50" />
            <p className="text-sm">暂无记忆</p>
            <p className="text-xs mt-1">聊天时，重要信息会自动保存到这里</p>
          </div>
        ) : (
          filteredMemories.map(memory => (
            <div
              key={memory.id}
              className="p-3 rounded-lg bg-gray-50 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 hover:border-purple-300 dark:hover:border-purple-600 transition-colors"
            >
              <div className="flex items-start gap-2 mb-2">
                {getStatusIcon(memory.status)}
                <div className="flex-1">
                  <div className="flex items-center justify-between mb-1">
                    <Badge className={getStatusColor(memory.status)}>
                      {memory.memory_type}
                    </Badge>
                    <span className="text-xs text-gray-500 dark:text-gray-400">
                      {new Date(memory.created_at).toLocaleDateString()}
                    </span>
                  </div>
                  <p className="text-sm text-gray-700 dark:text-gray-300 line-clamp-3">
                    {memory.content}
                  </p>
                </div>
              </div>
              <div className="space-y-1 mt-2">
                <div className="flex items-center gap-2">
                  <span className="text-xs text-gray-500 dark:text-gray-400">重要度</span>
                  <Progress value={memory.importance * 100} className="h-1.5 flex-1" />
                  <span className="text-xs font-medium text-gray-700 dark:text-gray-300">
                    {Math.round(memory.importance * 100)}%
                  </span>
                </div>
                <div className="flex items-center gap-4 text-xs text-gray-500 dark:text-gray-400">
                  <span>使用次数: {memory.usage_count}</span>
                  {memory.decay_score !== undefined && (
                    <span className="flex items-center gap-1">
                      <Clock className="w-3 h-3" />
                      衰减: {Math.round(memory.decay_score * 100)}%
                    </span>
                  )}
                </div>
              </div>
            </div>
          ))
        )}
      </CardContent>
    </Card>
  )
}
