"use client"

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Skeleton } from "@/components/ui/skeleton"
import { Memory } from "@/lib/types"
import { Calendar, Brain, Star, Archive, EyeOff, Clock } from "lucide-react"

interface MemoryTimelineProps {
  memories: Memory[]
  isLoading?: boolean
}

export default function MemoryTimeline({ memories, isLoading = false }: MemoryTimelineProps) {
  const getStatusIcon = (status: string) => {
    switch (status) {
      case "pinned":
        return <Star className="w-3 h-3 text-yellow-500" />
      case "archived":
        return <Archive className="w-3 h-3 text-gray-500" />
      case "forgotten":
        return <EyeOff className="w-3 h-3 text-red-500" />
      default:
        return <Brain className="w-3 h-3 text-purple-500" />
    }
  }

  const getStatusColor = (status: string) => {
    switch (status) {
      case "pinned":
        return "border-yellow-400 bg-yellow-50 dark:border-yellow-600 dark:bg-yellow-900/20"
      case "archived":
        return "border-gray-300 bg-gray-50 dark:border-gray-600 dark:bg-gray-800/20"
      case "forgotten":
        return "border-red-300 bg-red-50 dark:border-red-600 dark:bg-red-900/20"
      default:
        return "border-purple-300 bg-purple-50 dark:border-purple-600 dark:bg-purple-900/20"
    }
  }

  const sortedMemories = [...memories].sort((a, b) =>
    new Date(b.created_at).getTime() - new Date(a.created_at).getTime()
  )

  const groupByDate = (memoryList: Memory[]) => {
    const groups: { [key: string]: Memory[] } = {}
    memoryList.forEach(memory => {
      const date = new Date(memory.created_at).toLocaleDateString()
      if (!groups[date]) {
        groups[date] = []
      }
      groups[date].push(memory)
    })
    return groups
  }

  const groupedMemories = groupByDate(sortedMemories)

  if (isLoading) {
    return (
      <Card className="h-full">
        <CardHeader className="pb-3">
          <Skeleton className="h-6 w-32" />
        </CardHeader>
        <CardContent className="space-y-4">
          {[1, 2, 3].map(i => (
            <div key={i} className="space-y-2">
              <Skeleton className="h-4 w-24" />
              <div className="pl-6 space-y-2">
                <Skeleton className="h-20 w-full" />
              </div>
            </div>
          ))}
        </CardContent>
      </Card>
    )
  }

  return (
    <Card className="h-full flex flex-col">
      <CardHeader className="pb-3">
        <CardTitle className="text-lg flex items-center gap-2">
          <Calendar className="w-5 h-5" />
          记忆时间线
        </CardTitle>
      </CardHeader>
      <CardContent className="flex-1 overflow-y-auto">
        {Object.keys(groupedMemories).length === 0 ? (
          <div className="text-center py-8 text-gray-500 dark:text-gray-400">
            <Calendar className="w-10 h-10 mx-auto mb-2 opacity-50" />
            <p className="text-sm">暂无记忆</p>
            <p className="text-xs mt-1">记忆创建后会在这里显示</p>
          </div>
        ) : (
          <div className="space-y-6">
            {Object.entries(groupedMemories).map(([date, dateMemories]) => (
              <div key={date}>
                <h3 className="text-sm font-medium text-gray-600 dark:text-gray-400 mb-3 flex items-center gap-2">
                  <Calendar className="w-4 h-4" />
                  {date}
                </h3>
                <div className="space-y-3">
                  {dateMemories.map((memory, idx) => (
                    <div key={memory.id} className="relative pl-6">
                      {idx < dateMemories.length - 1 && (
                        <div className="absolute left-[7px] top-5 w-[2px] h-full bg-gray-200 dark:bg-gray-700" />
                      )}
                      <div className="absolute left-0 top-1.5 w-4 h-4 rounded-full bg-white dark:bg-gray-900 border-2 flex items-center justify-center z-10 border-purple-400 dark:border-purple-500">
                        {getStatusIcon(memory.status)}
                      </div>
                      <div className={`p-3 rounded-lg border ${getStatusColor(memory.status)}`}>
                        <div className="flex items-start justify-between mb-1">
                          <Badge variant="outline" className="text-xs">
                            {memory.memory_type}
                          </Badge>
                          <span className="text-xs text-gray-500 dark:text-gray-400 flex items-center gap-1">
                            <Clock className="w-3 h-3" />
                            {new Date(memory.created_at).toLocaleTimeString([], {
                              hour: "2-digit",
                              minute: "2-digit"
                            })}
                          </span>
                        </div>
                        <p className="text-sm text-gray-700 dark:text-gray-300 line-clamp-2">
                          {memory.content}
                        </p>
                        <div className="flex items-center gap-3 mt-2 text-xs text-gray-500 dark:text-gray-400">
                          <span>重要度: {Math.round(memory.importance * 100)}%</span>
                          <span>使用: {memory.usage_count}次</span>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  )
}
