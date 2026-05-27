import React from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Prism as SyntaxHighlighter } from "react-syntax-highlighter";
import { oneDark } from "react-syntax-highlighter/dist/esm/styles/prism";
import { cn } from "@/lib/utils";

// Wrapper to fix react-syntax-highlighter ref type incompatibility with React 19
const CodeHighlighter = SyntaxHighlighter as unknown as React.ComponentType<Record<string, unknown>>;

interface MarkdownProps {
  children: string;
  className?: string;
}

const Markdown: React.FC<MarkdownProps> = ({ children, className }) => {
  return (
    <ReactMarkdown
      className={cn("prose prose-sm md:prose-base max-w-none", className)}
      remarkPlugins={[remarkGfm]}
      components={{
        code({ node, className, children, ...props }) {
          const match = /language-(\w+)/.exec(className || "");
          return match ? (
            <div className="relative group">
              <CodeHighlighter
                style={oneDark}
                language={match[1]}
                PreTag="div"
                className="!mt-0 !mb-4 rounded-lg text-sm"
                {...props}
              >
                {String(children).replace(/\n$/, "")}
              </CodeHighlighter>
              <button
                onClick={() => {
                  navigator.clipboard.writeText(String(children));
                }}
                className="absolute right-2 top-2 bg-gray-700 text-gray-200 text-xs px-2 py-1 rounded opacity-0 group-hover:opacity-100 transition-opacity"
              >
                复制
              </button>
            </div>
          ) : (
            <code
              className={cn(
                "bg-gray-100 dark:bg-gray-800 text-pink-600 dark:text-pink-400 rounded px-1.5 py-0.5 text-sm font-mono",
                className
              )}
              {...props}
            >
              {children}
            </code>
          );
        },
        a: ({ ...props }) => (
          <a
            target="_blank"
            rel="noopener noreferrer"
            className="text-blue-600 dark:text-blue-400 hover:underline"
            {...props}
          />
        ),
        table: ({ ...props }) => (
          <div className="overflow-x-auto my-4">
            <table
              className="border-collapse border border-gray-300 dark:border-gray-600"
              {...props}
            />
          </div>
        ),
        th: ({ ...props }) => (
          <th
            className="border border-gray-300 dark:border-gray-600 px-3 py-1 bg-gray-100 dark:bg-gray-800"
            {...props}
          />
        ),
        td: ({ ...props }) => (
          <td
            className="border border-gray-300 dark:border-gray-600 px-3 py-1"
            {...props}
          />
        ),
        ul: ({ ...props }) => <ul className="list-disc pl-4 my-1" {...props} />,
        ol: ({ ...props }) => <ol className="list-decimal pl-4 my-1" {...props} />,
        blockquote: ({ ...props }) => (
          <blockquote
            className="border-l-4 border-gray-300 dark:border-gray-600 pl-4 italic my-2"
            {...props}
          />
        ),
        h1: ({ ...props }) => <h1 className="text-2xl font-bold my-4" {...props} />,
        h2: ({ ...props }) => <h2 className="text-xl font-semibold my-3" {...props} />,
        h3: ({ ...props }) => <h3 className="text-lg font-medium my-2" {...props} />,
      }}
    >
      {children}
    </ReactMarkdown>
  );
};

export default Markdown;
