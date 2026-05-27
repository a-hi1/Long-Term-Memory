"use client"

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Skeleton } from "@/components/ui/skeleton"
import { PersonaProfile } from "@/lib/types"
import { User, MessageSquare, Sparkles, Heart } from "lucide-react"

interface PersonaPanelProps {
  persona?: PersonaProfile
  isLoading?: boolean
}

export default function PersonaPanel({ persona, isLoading = false }: PersonaPanelProps) {
  if (isLoading) {
    return (
      <Card className="h-full">
        <CardHeader className="pb-3">
          <Skeleton className="h-6 w-32" />
        </CardHeader>
        <CardContent className="space-y-4">
          <Skeleton className="h-8 w-8 rounded-full" />
          <Skeleton className="h-4 w-1/2" />
          <Skeleton className="h-20 w-full" />
        </CardContent>
      </Card>
    )
  }

  if (!persona) {
    return (
      <Card className="h-full">
        <CardHeader className="pb-3">
          <CardTitle className="text-lg flex items-center gap-2">
            <User className="w-5 h-5" />
            你的画像
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="text-center py-8 text-gray-500 dark:text-gray-400">
            <User className="w-10 h-10 mx-auto mb-2 opacity-50" />
            <p className="text-sm">暂无画像</p>
            <p className="text-xs mt-1">聊天时，你的用户画像会自动构建</p>
          </div>
        </CardContent>
      </Card>
    )
  }

  return (
    <Card className="h-full flex flex-col">
      <CardHeader className="pb-3">
        <CardTitle className="text-lg flex items-center gap-2">
          <User className="w-5 h-5" />
          你的画像
        </CardTitle>
      </CardHeader>
      <CardContent className="flex-1 overflow-y-auto space-y-4">
        <div className="flex items-center gap-3">
          <div className="w-12 h-12 rounded-full bg-gradient-to-br from-purple-500 to-pink-500 flex items-center justify-center">
            <User className="w-6 h-6 text-white" />
          </div>
          <div>
            <h3 className="font-semibold text-gray-900 dark:text-white">
              {persona.name || "用户"}
            </h3>
            <p className="text-xs text-gray-500 dark:text-gray-400">
              更新于 {new Date(persona.updated_at).toLocaleDateString()}
            </p>
          </div>
        </div>

        <div className="space-y-2">
          <h4 className="text-sm font-medium text-gray-700 dark:text-gray-300 flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-yellow-500" />
            性格特征
          </h4>
          <div className="flex flex-wrap gap-2">
            {persona.personality_traits.map((trait, index) => (
              <Badge key={index} variant="secondary">
                {trait}
              </Badge>
            ))}
            {persona.personality_traits.length === 0 && (
              <span className="text-xs text-gray-500 dark:text-gray-400">
                尚未发现特征
              </span>
            )}
          </div>
        </div>

        <div className="space-y-2">
          <h4 className="text-sm font-medium text-gray-700 dark:text-gray-300 flex items-center gap-2">
            <Heart className="w-4 h-4 text-pink-500" />
            沟通风格
          </h4>
          <p className="text-sm text-gray-600 dark:text-gray-400">
            {typeof persona.communication_style === 'string' 
              ? persona.communication_style 
              : JSON.stringify(persona.communication_style)}
          </p>
        </div>

        {persona.bio && (
          <div className="space-y-2">
            <h4 className="text-sm font-medium text-gray-700 dark:text-gray-300 flex items-center gap-2">
              <MessageSquare className="w-4 h-4 text-blue-500" />
              个人简介
            </h4>
            <p className="text-sm text-gray-600 dark:text-gray-400 leading-relaxed">
              {persona.bio}
            </p>
          </div>
        )}

        {Object.keys(persona.preferences).length > 0 && (
          <div className="space-y-2">
            <h4 className="text-sm font-medium text-gray-700 dark:text-gray-300 flex items-center gap-2">
              <Heart className="w-4 h-4 text-red-500" />
              偏好设置
            </h4>
            <div className="space-y-1">
              {Object.entries(persona.preferences).map(([key, value]) => (
                <div key={key} className="flex justify-between text-sm">
                  <span className="text-gray-500 dark:text-gray-400 capitalize">
                    {key.replace(/_/g, " ")}:
                  </span>
                  <span className="text-gray-700 dark:text-gray-300 font-medium">
                    {String(value)}
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  )
}
