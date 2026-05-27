import Link from "next/link";
import { Button } from "@/components/ui/button";

export default function Home() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center p-6">
      <div className="max-w-2xl text-center">
        <h1 className="text-4xl font-bold mb-4">长期记忆 AI 助手</h1>
        <p className="text-muted-foreground mb-8">
          企业级 AI SaaS 应用，专注于持久化记忆、结构化召回、用户画像和工作连续性。
        </p>
        <Link href="/chat">
          <Button>开始聊天</Button>
        </Link>
      </div>
    </div>
  );
}
