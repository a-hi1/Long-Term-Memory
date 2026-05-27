"use client";

import { useState, useRef, useEffect, useCallback } from "react";
import { Send, Loader2, Bot, AlertCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import ChatMessage from "@/components/ChatMessage";
import ConversationSidebar from "@/components/ConversationSidebar";
import RightSidebar from "@/components/RightSidebar";
import { Message, Memory, Persona, EmbeddingStatusSummary, DebugInfo } from "@/lib/types";
import { apiClient } from "@/lib/utils";

const USER_ID = "demo_user";

export default function ChatPage() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [conversationId, setConversationId] = useState<string | undefined>();
  const [isLoading, setIsLoading] = useState(false);
  const [isStreaming, setIsStreaming] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [memories, setMemories] = useState<Memory[]>([]);
  const [persona, setPersona] = useState<Persona | null>(null);
  const [embeddingStatus, setEmbeddingStatus] = useState<EmbeddingStatusSummary | null>(null);
  const [debugInfo, setDebugInfo] = useState<DebugInfo | undefined>();
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const fetchMemories = useCallback(async () => {
    try {
      const data = await apiClient.getUserMemories(USER_ID);
      if (data.memories) setMemories(data.memories);
    } catch (err) {
      console.error("Failed to fetch memories:", err);
    }
  }, []);

  const fetchPersona = useCallback(async () => {
    try {
      const data = await apiClient.getUserPersona(USER_ID);
      if (data && data.id) setPersona(data);
    } catch (err) {
      console.error("Failed to fetch persona:", err);
    }
  }, []);

  const fetchEmbeddingStatus = useCallback(async () => {
    try {
      const data = await apiClient.getEmbeddingStatus(USER_ID);
      if (data) setEmbeddingStatus(data);
    } catch (err) {
      console.error("Failed to fetch embedding status:", err);
    }
  }, []);

  const handleSaveMemory = useCallback(async (content: string) => {
    try {
      await apiClient.createManualMemory(USER_ID, content);
      await fetchMemories();
      await fetchEmbeddingStatus();
    } catch (err) {
      console.error("Failed to save memory:", err);
    }
  }, [fetchMemories, fetchEmbeddingStatus]);

  const handleDeleteMemory = useCallback(async (id: string) => {
    try {
      await apiClient.deleteMemory(id);
      setMemories((prev) => prev.filter((m) => m.id !== id));
    } catch (err) {
      console.error("Failed to delete memory:", err);
    }
  }, []);

  const handleRepairEmbeddings = useCallback(async () => {
    try {
      await apiClient.triggerEmbeddingRepair();
      await fetchMemories();
      await fetchEmbeddingStatus();
    } catch (err) {
      console.error("Failed to repair embeddings:", err);
    }
  }, [fetchMemories, fetchEmbeddingStatus]);

  useEffect(() => {
    fetchMemories();
    fetchPersona();
    fetchEmbeddingStatus();
  }, [fetchMemories, fetchPersona, fetchEmbeddingStatus]);

  const loadConversation = async (id: string) => {
    try {
      setIsLoading(true);
      const conversation = await apiClient.getConversation(id);
      setMessages(conversation.messages);
      setConversationId(id);
      setError(null);
    } catch (err) {
      setError("加载对话失败");
      console.error(err);
    } finally {
      setIsLoading(false);
    }
  };

  const handleNewConversation = () => {
    setMessages([]);
    setConversationId(undefined);
    setError(null);
    setDebugInfo(undefined);
  };

  const handleSelectConversation = (id: string) => {
    if (id !== conversationId) {
      loadConversation(id);
    }
  };

  const handleSend = async () => {
    if (!input.trim() || isStreaming) return;

    const userMessage: Message = {
      id: `temp-${Date.now()}`,
      role: "user",
      content: input,
      created_at: new Date().toISOString(),
    };

    setMessages((prev) => [...prev, userMessage]);
    setInput("");
    setError(null);

    let currentContent = "";
    let assistantMessageId: string | undefined;
    let newConversationId: string | undefined = conversationId;

    const assistantMessage: Message = {
      id: `temp-assistant-${Date.now()}`,
      role: "assistant",
      content: "",
      created_at: new Date().toISOString(),
    };

    setMessages((prev) => [...prev, assistantMessage]);
    setIsStreaming(true);

    try {
      await apiClient.chatStream(
        { message: input, conversation_id: conversationId },
        (event) => {
            if (event.type === "delta" && event.content) {
              currentContent += event.content;
              setMessages((prev) =>
                prev.map((m) =>
                  m.id === assistantMessage.id ? { ...m, content: currentContent } : m
                )
              );
            }
            if (event.type === "debug" && event.debug_info) {
              setDebugInfo(event.debug_info);
            }
            if (event.conversation_id && !newConversationId) {
              newConversationId = event.conversation_id;
              setConversationId(newConversationId);
            }
            if (event.message_id) {
              assistantMessageId = event.message_id;
            }
          },
        (err) => {
          setError(err.message || "出了点问题");
        },
        () => {
          setIsStreaming(false);
          if (assistantMessageId) {
            setMessages((prev) =>
              prev.map((msg) =>
                msg.id === assistantMessage.id
                  ? { ...msg, id: assistantMessageId! }
                  : msg
              )
            );
          }
          setTimeout(() => {
            fetchMemories();
            fetchPersona();
            fetchEmbeddingStatus();
          }, 2000);
        }
      );
    } catch (err) {
      setError("发送消息失败");
      console.error(err);
      setIsStreaming(false);
    }
  };

  return (
    <div className="flex h-screen bg-gray-50 dark:bg-gray-900">
      <ConversationSidebar
        currentConversationId={conversationId}
        onSelectConversation={handleSelectConversation}
        onNewConversation={handleNewConversation}
      />

      <div className="flex-1 flex flex-col min-w-0">
        <header className="bg-white dark:bg-gray-800 border-b border-gray-200 dark:border-gray-700 p-4">
          <div className="flex items-center gap-3">
            <Bot className="w-8 h-8 text-purple-600" />
            <div>
              <h1 className="text-xl font-semibold text-gray-900 dark:text-white">
                长期记忆助手
              </h1>
              <p className="text-sm text-gray-500 dark:text-gray-400">
                具备持久记忆的 AI 助手
              </p>
            </div>
          </div>
        </header>

        <div className="flex-1 overflow-y-auto">
          {error ? (
            <div className="flex items-center justify-center h-full">
              <div className="text-center p-6 max-w-md">
                <AlertCircle className="w-12 h-12 text-red-500 mx-auto mb-3" />
                <p className="text-red-600 dark:text-red-400 mb-2">{error}</p>
                <Button
                  onClick={() => setError(null)}
                  variant="secondary"
                  className="mt-2"
                >
                  关闭
                </Button>
              </div>
            </div>
          ) : messages.length === 0 ? (
            <div className="flex items-center justify-center h-full">
              <div className="text-center p-6">
                <Bot className="w-16 h-16 text-purple-600 mx-auto mb-4" />
                <h2 className="text-xl font-semibold text-gray-900 dark:text-white mb-2">
                  欢迎！
                </h2>
                <p className="text-gray-500 dark:text-gray-400 max-w-md">
                  发送消息开始对话。你的对话会自动保存。
                </p>
              </div>
            </div>
          ) : (
            <div className="max-w-4xl mx-auto p-4">
              {messages.map((msg, idx) => (
                <ChatMessage
                  key={msg.id}
                  message={msg}
                  isStreaming={idx === messages.length - 1 && isStreaming}
                  onSaveMemory={handleSaveMemory}
                />
              ))}
              <div ref={messagesEndRef} />
            </div>
          )}
        </div>

        <div className="bg-white dark:bg-gray-800 border-t border-gray-200 dark:border-gray-700 p-4">
          <div className="max-w-4xl mx-auto">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                handleSend();
              }}
              className="flex gap-3"
            >
              <Input
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder="输入消息..."
                disabled={isStreaming}
                className="flex-1"
              />
              <Button
                type="submit"
                disabled={isStreaming || !input.trim()}
                className="bg-purple-600 hover:bg-purple-700 text-white"
              >
                {isStreaming ? (
                  <Loader2 className="w-4 h-4 animate-spin mr-2" />
                ) : (
                  <Send className="w-4 h-4 mr-2" />
                )}
                {isStreaming ? "发送中..." : "发送"}
              </Button>
            </form>
          </div>
        </div>
      </div>

      <RightSidebar
        memories={memories}
        persona={persona}
        embeddingStatus={embeddingStatus}
        debugInfo={debugInfo ?? null}
        onDeleteMemory={handleDeleteMemory}
        onRepairEmbeddings={handleRepairEmbeddings}
      />
    </div>
  );
}
