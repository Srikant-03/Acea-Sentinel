"use client"

import { X, Bug, FileText, Download, Eye, Square } from "lucide-react"

interface FullScreenVSCodeProps {
    vscodeUrl: string
    projectId: string | null
    projectType: string
    previewUrl: string | null
    showWelcomeBanner: boolean
    vsCodePort: number
    onClose: () => void
    onDebug: () => void
    onDocs: () => void
    onDownload: () => void
    onStop: () => void
    onDismissBanner: () => void
}

/**
 * Full-screen VS Code overlay with header toolbar and welcome banner.
 */
export function FullScreenVSCode({
    vscodeUrl, projectId, projectType, previewUrl,
    showWelcomeBanner, vsCodePort,
    onClose, onDebug, onDocs, onDownload, onStop, onDismissBanner,
}: FullScreenVSCodeProps) {
    return (
        <div className="fixed inset-0 z-[100] bg-black flex flex-col">
            {/* Header Bar */}
            <div className="h-12 bg-zinc-900 border-b border-zinc-700 flex items-center justify-between px-4 shrink-0">
                <div className="flex items-center gap-4">
                    <button
                        onClick={onClose}
                        className="flex items-center gap-2 text-zinc-400 hover:text-white transition-colors text-sm font-medium"
                    >
                        <X className="w-4 h-4" />
                        Back to War Room
                    </button>
                    <span className="text-zinc-500 text-xs">|</span>
                    <span className="text-zinc-400 text-xs font-mono">
                        Project: {projectId?.slice(0, 12)}...
                    </span>
                    <span className="px-2 py-0.5 bg-emerald-500/20 text-emerald-400 text-[10px] font-bold rounded uppercase">
                        {projectType}
                    </span>
                </div>

                <div className="flex items-center gap-3">
                    <button
                        onClick={onDebug}
                        className="flex items-center gap-1.5 px-3 py-1.5 bg-zinc-800 hover:bg-zinc-700 text-amber-400 hover:text-amber-300 rounded-md text-xs font-medium transition-all border border-zinc-700"
                    >
                        <Bug className="w-3.5 h-3.5" />
                        AI Debug
                    </button>
                    <button
                        onClick={onDocs}
                        className="flex items-center gap-1.5 px-3 py-1.5 bg-zinc-800 hover:bg-zinc-700 text-violet-400 hover:text-violet-300 rounded-md text-xs font-medium transition-all border border-zinc-700"
                    >
                        <FileText className="w-3.5 h-3.5" />
                        Docs
                    </button>
                    <button
                        onClick={onDownload}
                        className="flex items-center gap-1.5 px-3 py-1.5 bg-zinc-800 hover:bg-zinc-700 text-sky-400 hover:text-sky-300 rounded-md text-xs font-medium transition-all border border-zinc-700"
                    >
                        <Download className="w-3.5 h-3.5" />
                        Download
                    </button>

                    <span className="text-zinc-600">|</span>

                    {previewUrl && (
                        <a
                            href={previewUrl}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="flex items-center gap-1.5 px-3 py-1.5 bg-cyan-600/20 hover:bg-cyan-600/30 text-cyan-400 hover:text-cyan-300 rounded-md text-xs font-medium transition-all border border-cyan-600/30"
                        >
                            <Eye className="w-3.5 h-3.5" />
                            Open Preview ↗
                        </a>
                    )}

                    <button
                        onClick={onStop}
                        className="flex items-center gap-1.5 px-3 py-1.5 bg-red-950/50 hover:bg-red-900/50 text-red-400 hover:text-red-300 rounded-md text-xs font-medium transition-all border border-red-800/50"
                    >
                        <Square className="w-3.5 h-3.5" />
                        Stop
                    </button>
                </div>
            </div>

            {/* VS Code iframe */}
            <iframe
                src={vscodeUrl}
                className="flex-1 w-full border-none"
                title="VS Code"
                allow="clipboard-read; clipboard-write"
                sandbox="allow-same-origin allow-scripts allow-forms allow-modals allow-downloads allow-popups"
            />

            {/* Welcome Banner */}
            {showWelcomeBanner && (
                <div className="absolute top-16 left-1/2 transform -translate-x-1/2 bg-gradient-to-r from-cyan-600 to-blue-600 text-white px-8 py-5 rounded-xl shadow-2xl z-50 max-w-lg animate-in slide-in-from-top duration-500">
                    <div className="flex items-start gap-4">
                        <span className="text-3xl">👋</span>
                        <div className="flex-1">
                            <h3 className="font-bold text-lg mb-2">Welcome to Your VS Code Environment!</h3>
                            <ul className="text-sm space-y-1.5 text-cyan-100">
                                <li className="flex items-center gap-2">
                                    <span className="text-green-300">✅</span>
                                    Your {projectType} app is running on port {vsCodePort}
                                </li>
                                <li className="flex items-center gap-2">
                                    <span className="text-green-300">✅</span>
                                    Hot-reload enabled - edit and save to see changes
                                </li>
                                <li className="flex items-center gap-2">
                                    <span className="text-green-300">✅</span>
                                    Open terminal with <kbd className="px-1 py-0.5 bg-black/30 rounded text-xs font-mono">Ctrl+`</kbd>
                                </li>
                                <li className="flex items-center gap-2">
                                    <span className="text-green-300">✅</span>
                                    Check <code className="px-1 py-0.5 bg-black/30 rounded text-xs font-mono">INSTRUCTIONS.md</code> for more info
                                </li>
                            </ul>
                            <button
                                onClick={onDismissBanner}
                                className="mt-4 px-4 py-1.5 bg-white/20 hover:bg-white/30 text-white text-xs font-bold rounded-md transition-all"
                            >
                                Got it!
                            </button>
                        </div>
                    </div>
                </div>
            )}

            {/* Sandbox Status Indicator */}
            <div className="absolute bottom-4 right-4 flex items-center gap-2 bg-black/80 backdrop-blur-sm px-3 py-1.5 rounded-full border border-emerald-500/30 z-50">
                <div className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
                <span className="text-[10px] font-bold text-emerald-400 uppercase tracking-wider">E2B Sandbox Active</span>
            </div>
        </div>
    )
}
