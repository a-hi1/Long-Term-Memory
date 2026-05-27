import React, { useState } from "react";
import { User, Bot, Save, Check } from "lucide-react";
import { Message } from "@/lib/types";
import Markdown from "./Markdown";
import { Button } from "./ui/button";
import { cn } from "@/lib/utils";
import { apiClient } from "@/lib/utils";

interface ChatMessageProps {
  message: Message;
  isStreaming?: boolean;
  onSaveMemory?: (content: string) => void;
}

const ChatMessage: React.FC<ChatMessageProps> = ({ message, isStreaming, onSaveMemory }) => {
  const isUser = message.role === "user";
  const [isSaving, setIsSaving] = useState(false);
  const [isSaved, setIsSaved] = useState(false);

  const handleSave = async () => {
    if (!onSaveMemory) return;
    setIsSaving(true);
    try {
      await onSaveMemory(message.content);
      setIsSaved(true);
      setTimeout(() => setIsSaved(false), 2000);
    } catch (e) {
      console.error("Failed to save memory:", e);
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <div
      className={cn(
        "flex w-full gap-4 py-4 border-b border-gray-100 dark:border-gray-800",
        isUser ? "flex-row-reverse" : "flex-row"
      )}
    >
      <div
        className={cn(
          "flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center",
          isUser ? "bg-blue-500" : "bg-purple-500"
        )}
      >
        {isUser ? (
          <User className="w-4 h-4 text-white" />
        ) : (
          <Bot className="w-4 h-4 text-white" />
        )}
      </div>

      <div
        className={cn(
          "flex-1 max-w-3xl",
          isUser ? "text-right" : "text-left"
        )}
      >
        <div className="flex items-center gap-2 mb-1">
          <span className="text-sm font-medium text-gray-900 dark:text-gray-100">
            {isUser ? "你" : "助手"}
          </span>
          <span className="text-xs text-gray-500">
            {new Date(message.created_at).toLocaleTimeString()}
          </span>
          {!isStreaming && (
            <Button
              variant="ghost"
              size="sm"
              onClick={handleSave}
              disabled={isSaving}
              className="h-6 w-6 p-0 ml-2"
            >
              {isSaved ? (
                <Check className="w-3 h-3 text-green-500" />
              ) : (
                <Save className="w-3 h-3 text-gray-500 hover:text-purple-600" />
              )}
            </Button>
          )}
        </div>

        <div
          className={cn(
            "text-gray-800 dark:text-gray-200",
            isUser
              ? "bg-gray-100 dark:bg-gray-800 rounded-lg p-3 inline-block text-left"
              : ""
          )}
        >
          {isUser ? (
            <p className="whitespace-pre-wrap">{message.content}</p>
          ) : (
            <Markdown className={cn(isStreaming && "animate-pulse")}>
              {message.content}
            </Markdown>
          )}
        </div>
      </div>
    </div>
  );
};

export default ChatMessage;
