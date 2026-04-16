"use client"

import React, { useMemo, useState, useTransition } from "react"
import { AgentStage } from "@/components/war-room/AgentStage"
import { LiveFeed } from "@/components/war-room/LiveFeed"
import { SystemLaneWalker } from "@/components/war-room/SystemLaneWalker"
import {
    Brain, Code, Shield, Eye, Database, Rocket, Laptop, X,
    Play, Square, Bug, Download, FileText, Wand2, Zap, Radio, Layout, Podcast, Monitor, Clock
} from "lucide-react"
import { signOut } from "next-auth/react"
import { socket } from "@/lib/socket"
import FileExplorer from "@/components/explorer/FileExplorer"
import { CodeEditor } from "@/components/ide/CodeEditor"
import { PreviewPanel } from "@/components/preview/PreviewPanel"
import { cn } from "@/lib/utils"
import { StatusPanel } from "@/components/war-room/StatusPanel"
import { LogPanel } from "@/components/war-room/LogPanel"
import { MetricsDashboard } from "@/components/war-room/MetricsDashboard"
import { TimeTravel } from "@/components/war-room/TimeTravel"
import { NetworkMap } from "@/components/war-room/NetworkMap"
import { SystemHealth } from "@/components/war-room/SystemHealth"

// Extracted hooks, components, and utilities
import { useWarRoomSocket } from "./hooks/useWarRoomSocket"
import { useWarRoomActions } from "./hooks/useWarRoomActions"
import { useStudioMode } from "./hooks/useStudioMode"
import { StudioModals } from "./components/StudioModals"
import { FullScreenVSCode } from "./components/FullScreenVSCode"
import { buildFileTree } from "./lib/buildFileTree"

export default function WarRoomClient() {
    // --- LOCAL UI STATE (only used by this component) ---
    const [prompt, setPrompt] = useState("")
    const [techStack, setTechStack] = useState("Auto-detect")
    const [selectedFile, setSelectedFile] = useState<string | null>(null)
    const [isSigningOut, startSignOutTransition] = useTransition()

    // --- SOCKET HOOK: all real-time state ---
    const ws = useWarRoomSocket()

    // --- ACTIONS HOOK: all API handlers ---
    const actions = useWarRoomActions({
        projectId: ws.projectId,
        addLog: ws.addLog,
        setIsProcessing: ws.setIsProcessing,
        setLogs: (() => {}) as any, // logs are managed by socket hook
        setShowIDE: ws.setShowIDE,
        setFiles: ws.setFiles,
        setFileList: ws.setFileList,
        setSelectedFile,
        selectedFile,
        executionStatus: ws.executionStatus,
        setExecutionStatus: ws.setExecutionStatus,
        setIsLoadingPreview: ws.setIsLoadingPreview,
        setLoadingStage: ws.setLoadingStage,
        setShowPreview: ws.setShowPreview,
        setVscodeUrl: ws.setVscodeUrl,
        setSandboxId: ws.setSandboxId,
        setPreviewUrl: ws.setPreviewUrl,
        setExecutionLogs: ws.setExecutionLogs,
        setActiveTab: ws.setActiveTab,
        setShowFullScreenVSCode: ws.setShowFullScreenVSCode,
        setShowWelcomeBanner: ws.setShowWelcomeBanner,
        setBrowserTestResults: ws.setBrowserTestResults,
        setBrowserTestRunning: ws.setBrowserTestRunning,
        setBrowserTestProgress: ws.setBrowserTestProgress,
    })

    // --- STUDIO MODE HOOK ---
    const studio = useStudioMode({
        projectId: ws.projectId,
        executionStatus: ws.executionStatus,
        vscodeUrl: ws.vscodeUrl,
        addLog: ws.addLog,
        setShowIDE: ws.setShowIDE,
        setActiveTab: ws.setActiveTab,
        setShowFullScreenVSCode: ws.setShowFullScreenVSCode,
        handleExecute: actions.handleExecute,
    })

    // --- DERIVED STATE ---
    const fileTree = useMemo(() => buildFileTree(ws.fileList), [ws.fileList])

    const getLanguage = (filename: string) => {
        const ext = filename.split('.').pop()?.toLowerCase()
        if (ext === 'html') return 'html'
        if (ext === 'css') return 'css'
        if (ext === 'tsx' || ext === 'ts') return 'typescript'
        return 'javascript'
    }

    const formatTime = (seconds: number) => {
        const mins = Math.floor(seconds / 60)
        const secs = seconds % 60
        return `${mins}:${secs.toString().padStart(2, '0')}`
    }

    const handleSignOut = () => {
        startSignOutTransition(() => {
            void signOut({ callbackUrl: "/" })
        })
    }

    // ========================= RENDER =========================
    return (
        <>
            <main className="min-h-screen bg-[#09090b] text-zinc-200 p-6 overflow-hidden relative font-sans selection:bg-white/20">
                <div className="absolute inset-0 bg-[#09090b] pointer-events-none" />
                <div className="absolute inset-0 opacity-[0.02] pointer-events-none bg-[radial-gradient(circle_at_center,#ffffff_1px,transparent_1px)] [background-size:24px_24px]" />

                <div className="relative z-10 flex gap-6 h-[calc(100vh-3rem)] w-full">

                    {/* ===== LEFT PANEL: Mission Control ===== */}
                    <div className="w-[22%] min-w-[280px] bg-white/5 backdrop-blur-xl border border-white/5 p-6 rounded-3xl flex flex-col shadow-2xl shrink-0 overflow-y-auto custom-scrollbar">
                        <div className="mb-8 flex items-center justify-between gap-3">
                            <h2 className="text-xl font-orbitron font-bold tracking-widest text-white/90 uppercase drop-shadow-[0_0_10px_rgba(255,255,255,0.3)]">Mission Control</h2>
                            <button
                                type="button"
                                onClick={handleSignOut}
                                disabled={isSigningOut}
                                className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-3 py-2 font-orbitron text-[10px] font-bold uppercase tracking-[0.2em] text-rose-200 transition-all hover:bg-rose-500/20 hover:border-rose-400/40 disabled:cursor-not-allowed disabled:opacity-60"
                            >
                                {isSigningOut ? "Signing Out" : "Sign Out"}
                            </button>
                        </div>

                        {ws.projectId && (
                            <div className="mb-8 space-y-2">
                                <button onClick={() => ws.setShowIDE(!ws.showIDE)} className="w-full py-3 rounded-xl font-orbitron text-[10px] font-bold tracking-[0.2em] flex items-center justify-center gap-2 border border-blue-900/30 bg-blue-950/40 text-blue-400 hover:bg-blue-900/60 hover:border-blue-700/50 hover:shadow-[0_0_20px_rgba(59,130,246,0.2)] transition-all uppercase">
                                    {ws.showIDE ? <X className="w-4 h-4" /> : <Laptop className="w-4 h-4" />}
                                    {ws.showIDE ? "DISCONNECT CORE" : "ACCESS CODEBASE"}
                                </button>

                                {ws.showIDE && studio.appMode === 'preview' && (
                                    <button onClick={studio.handleEnterStudio} className="w-full py-2 rounded-xl font-orbitron text-[10px] font-bold tracking-[0.2em] flex items-center justify-center gap-2 border border-purple-900/30 bg-purple-950/20 text-purple-400 hover:bg-purple-900/40 hover:border-purple-700/50 transition-all uppercase">
                                        <Monitor className="w-4 h-4" /> ENTER STUDIO MODE
                                    </button>
                                )}

                                {ws.showIDE && studio.appMode === 'studio' && (
                                    <button onClick={actions.handleStop} className="w-full py-2 bg-purple-500/20 border border-purple-500/50 text-purple-300 hover:bg-purple-500/30 hover:text-white transition-all rounded-xl text-center text-[10px] font-bold font-orbitron tracking-widest animate-pulse flex items-center justify-center gap-2 group">
                                        <Square className="w-3 h-3 group-hover:text-rose-400" />
                                        STUDIO MODE ACTIVE
                                    </button>
                                )}

                                {ws.executionStatus === 'running' && ws.timeoutSeconds > 0 && (
                                    <div className="w-full py-1.5 bg-zinc-900 border border-zinc-800 rounded-lg flex items-center justify-center gap-2 text-zinc-400 font-mono text-xs">
                                        <Clock className="w-3 h-3" />
                                        <span>{formatTime(ws.timeoutSeconds)}</span>
                                    </div>
                                )}

                                <div className="w-full rounded-xl border border-amber-500/20 bg-amber-500/10 px-3 py-2 text-[10px] font-orbitron uppercase tracking-[0.18em] text-amber-200">
                                    Sandbox times out in 10 minutes.
                                </div>
                            </div>
                        )}

                        {/* Input Area */}
                        <div className="space-y-4">
                            <select value={techStack} onChange={(e) => setTechStack(e.target.value)} className="w-full bg-black/20 border border-white/10 rounded-xl p-3 text-[10px] font-orbitron font-bold uppercase tracking-widest text-slate-400 outline-none hover:border-white/20 transition-colors focus:border-cyan-500/50">
                                <option value="Auto-detect">AUTO-DETECT PROTOCOL</option>
                                <option value="Next.js + Tailwind">NEXT.JS + TAILWIND (REACT)</option>
                                <option value="Python FastAPI">PYTHON FASTAPI (BACKEND)</option>
                                <option value="Node.js Express">NODE.JS EXPRESS (BACKEND)</option>
                                <option value="Vue.js + Vite">VUE.JS + VITE</option>
                                <option value="HTML/CSS/JS">VANILLA HTML/CSS/JS</option>
                            </select>

                            <div className="relative w-full h-48 bg-black border border-white/10 rounded-xl overflow-hidden group hover:border-white/20 transition-colors focus-within:border-cyan-500/50 shadow-[inset_0_2px_10px_rgba(0,0,0,0.5)] flex flex-col">
                                <div className="flex-1 overflow-y-auto custom-scrollbar relative z-10">
                                    <textarea
                                        className="w-full h-full bg-transparent border-none p-4 text-[12px] text-cyan-100/90 resize-none outline-none font-mono placeholder:text-slate-600 block"
                                        value={prompt}
                                        onChange={(e) => setPrompt(e.target.value)}
                                        disabled={ws.isProcessing}
                                        placeholder={"e.g. Build a modern task management app with user authentication, drag-and-drop kanban board, due dates, and a clean dark-themed UI"}
                                    />
                                </div>
                                <div className="relative shrink-0 h-16 w-full bg-black border-t border-white/5 z-0">
                                    <SystemLaneWalker
                                        className="h-16 w-full"
                                        entities={[
                                            { video: "/videos/robot.mp4", name: "Virtuoso", intro: "Execute flawlessly" },
                                            { video: "/videos/shiel.mp4", name: "Sentinel", intro: "Scan threats" },
                                            { video: "/videos/Settings.mp4", name: "Oracle", intro: "Predict outcomes" },
                                            { video: "/videos/Brain.mp4", name: "Architect", intro: "Design systems" },
                                            { video: "/videos/Eyes.mp4", name: "Warden", intro: "Lock down" },
                                            { video: "/videos/Earth.mp4", name: "Advisor", intro: "Guide decisions" }
                                        ]}
                                    />
                                </div>
                            </div>

                            <button onClick={() => actions.startMission(prompt, techStack)} disabled={ws.isProcessing || !prompt} className="w-full bg-white/5 hover:bg-white/10 border border-white/10 hover:border-white/20 text-zinc-200 font-orbitron font-bold py-4 rounded-xl flex items-center justify-center gap-3 uppercase text-[10px] tracking-[0.3em] shadow-[0_0_20px_rgba(255,255,255,0.05)] hover:shadow-[0_0_30px_rgba(255,255,255,0.1)] transition-all">
                                {ws.isProcessing ? <Zap className="w-4 h-4 animate-pulse text-white" /> : "INITIATE LAUNCH"}
                            </button>

                            {/* Tactical Buttons */}
                            <div className="flex gap-2">
                                {[
                                    {
                                        icon: Play, label: 'RUN SYSTEM',
                                        onClick: () => {
                                            if (ws.executionStatus === 'running') {
                                                ws.setShowIDE(true); ws.setActiveTab('preview')
                                            } else { actions.handleExecute() }
                                        },
                                        color: ws.executionStatus === 'running'
                                            ? 'text-emerald-400 border-emerald-500/30 bg-emerald-500/10 hover:bg-emerald-500/20 shadow-[0_0_15px_rgba(16,185,129,0.3)]'
                                            : 'text-emerald-300 hover:text-emerald-200'
                                    },
                                    { icon: Bug, label: 'DEBUG MODULE', onClick: actions.handleDebug, color: 'text-amber-300 hover:text-amber-200' },
                                    { icon: FileText, label: 'DOCS MANIFEST', onClick: actions.handleGenerateDocs, color: 'text-violet-300 hover:text-violet-200' },
                                    { icon: Download, label: 'EXPORT ZIP', onClick: actions.handleDownload, color: 'text-sky-300 hover:text-sky-200' }
                                ].map((btn, i) => (
                                    <div key={i} className="relative group flex-1">
                                        <button onClick={btn.onClick} className={cn("flex items-center justify-center h-10 w-full rounded-lg border border-white/5 bg-white/5 hover:bg-white/10 transition-all shadow-md active:scale-95", btn.color)}>
                                            <btn.icon className="w-4 h-4" />
                                        </button>
                                        <div className="absolute bottom-full mb-2 left-1/2 -translate-x-1/2 bg-zinc-900 border border-white/10 text-zinc-300 text-[9px] font-bold px-2 py-1 rounded opacity-0 group-hover:opacity-100 transition-opacity whitespace-nowrap pointer-events-none z-50 uppercase tracking-widest shadow-xl">
                                            {btn.label}
                                            <div className="absolute top-full left-1/2 -translate-x-1/2 w-2 h-2 bg-zinc-900 border-r border-b border-white/10 rotate-45 -mt-1" />
                                        </div>
                                    </div>
                                ))}
                            </div>

                            {/* Dashboard */}
                            <div className="space-y-4 mt-6 border-t border-white/5 pt-6">
                                <StatusPanel agents={ws.agents} agentLogs={ws.agentLogs} />
                                <MetricsDashboard data={ws.metricsData} />
                                <SystemHealth />
                                <NetworkMap />
                                <TimeTravel states={ws.states} currentIdx={ws.currentStateIdx} onNavigate={ws.setCurrentStateIdx} />
                            </div>
                        </div>
                    </div>

                    {/* ===== CENTER PANEL ===== */}
                    <div className="flex-1 flex flex-col relative min-w-0">
                        {ws.showIDE && (
                            <div className="flex items-center justify-between mb-4 px-2 bg-zinc-950/80 backdrop-blur-md py-2 border-b border-white/5 z-50">
                                <div className="flex items-center bg-black/40 border border-white/5 p-1 rounded-xl flex-1 max-w-xl mx-auto backdrop-blur-sm">
                                    <button
                                        onClick={() => ws.setActiveTab('codebase')}
                                        className={cn(
                                            "flex-1 flex items-center justify-center gap-2 py-2 rounded-lg font-orbitron font-bold text-[12px] tracking-widest uppercase transition-all duration-300 relative overflow-hidden",
                                            ws.activeTab === 'codebase'
                                                ? "text-zinc-100 shadow-[0_0_15px_rgba(255,255,255,0.05)] bg-white/5 border border-white/10"
                                                : "text-zinc-600 hover:text-zinc-400 hover:bg-white/5"
                                        )}
                                    >
                                        <Layout className="w-3 h-3" /> CODEBASE
                                    </button>
                                    <button
                                        onClick={() => ws.setActiveTab('preview')}
                                        className={cn(
                                            "flex-1 flex items-center justify-center gap-2 py-2 rounded-lg font-orbitron font-bold text-[12px] tracking-widest uppercase transition-all duration-300 relative overflow-hidden",
                                            ws.activeTab === 'preview'
                                                ? "text-zinc-100 shadow-[0_0_15px_rgba(255,255,255,0.05)] bg-white/5 border border-white/10"
                                                : "text-zinc-600 hover:text-zinc-400 hover:bg-white/5"
                                        )}
                                    >
                                        <Eye className="w-3 h-3" /> PREVIEW
                                    </button>
                                </div>


                                {ws.showPreview && (ws.previewUrl || ws.isLoadingPreview) && (
                                    <div className="absolute inset-0 z-20">
                                        <PreviewPanel
                                            projectId={ws.projectId || undefined}
                                            previewUrl={ws.previewUrl || undefined}
                                            studioUrl={ws.vscodeUrl || undefined}
                                            techStack={ws.previewTechStack}
                                            isLoading={ws.isLoadingPreview}
                                            loadingStage={ws.loadingStage}
                                            onClose={() => {
                                                ws.setShowPreview(false)
                                                if (ws.previewUrl && ws.executionStatus === 'running') actions.handleStop()
                                            }}
                                            mode={studio.appMode}
                                            onModeSwitch={(m) => m === 'studio' ? studio.handleEnterStudio() : studio.handleExitStudio()}
                                            onRunBrowserTest={actions.handleRunBrowserTest}
                                            browserTestResults={ws.browserTestResults}
                                            browserTestProgress={ws.browserTestProgress}
                                            browserTestRunning={ws.browserTestRunning}
                                            onSendToFix={actions.handleSendToFix}
                                            onClearBrowserTest={actions.handleClearBrowserTest}
                                        />
                                    </div>
                                )}

                                <button
                                    onClick={() => ws.setShowLiveFeed(!ws.showLiveFeed)}
                                    className={cn(
                                        "p-2 rounded-lg border transition-all duration-300 ml-4 absolute top-2 right-2 z-10",
                                        ws.showLiveFeed
                                            ? "bg-white/5 border-white/10 text-zinc-300 shadow-[0_0_10px_rgba(255,255,255,0.05)]"
                                            : "bg-transparent border-transparent text-zinc-700 hover:text-zinc-400"
                                    )}
                                >
                                    <Podcast className="w-4 h-4" />
                                </button>
                            </div>
                        )}

                        {/* Main Content Area */}
                        <div className="flex-1 relative overflow-hidden flex bg-[#09090b] rounded-2xl border border-white/5 shadow-2xl">
                            {ws.showIDE ? (
                                ws.activeTab === 'codebase' ? (
                                    ws.vscodeUrl ? (
                                        <div className="h-full w-full relative">
                                            <iframe src={ws.vscodeUrl} className="h-full w-full border-none" title="VS Code" allow="clipboard-read; clipboard-write" />
                                            <div className="absolute top-2 right-2 flex items-center gap-2 bg-black/80 backdrop-blur-sm px-3 py-1.5 rounded-full border border-emerald-500/30">
                                                <div className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
                                                <span className="text-[10px] font-bold text-emerald-400 uppercase tracking-wider">Sandbox Active</span>
                                            </div>
                                        </div>
                                    ) : (
                                        <div className="h-full w-full flex">
                                            <div className="w-64 shrink-0 border-r border-white/10 bg-zinc-900/40 backdrop-blur-md flex flex-col">
                                                <div className="p-3 border-b border-white/5">
                                                    <span className="text-[10px] font-bold text-zinc-500 tracking-[0.2em] uppercase">Explorer</span>
                                                </div>
                                                <div className="flex-1 overflow-y-auto custom-scrollbar">
                                                    <FileExplorer
                                                        projectId={ws.projectId || 'demo'}
                                                        files={fileTree}
                                                        onFileSelect={setSelectedFile}
                                                        onFileDelete={actions.handleDeleteFile}
                                                        readOnly={studio.appMode === 'preview'}
                                                        onRefresh={() => ws.projectId && actions.fetchProjectFiles(ws.projectId)}
                                                    />
                                                </div>
                                            </div>
                                            <div className="flex-1 relative bg-[#09090b]">
                                                {selectedFile ? (
                                                    <>
                                                        <div className="h-9 border-b border-white/5 flex items-center px-4 gap-2 bg-zinc-900/20">
                                                            <span className="text-zinc-500 text-xs hover:text-zinc-300 cursor-pointer transition-colors">src</span>
                                                            <span className="text-zinc-700 text-[10px]">/</span>
                                                            <span className="text-zinc-300 text-xs font-medium">{selectedFile.split('/').pop()}</span>
                                                        </div>
                                                        <div className="flex-1 overflow-hidden h-[calc(100%-36px)]">
                                                            <CodeEditor code={ws.files[selectedFile] || ""} language={getLanguage(selectedFile)} />
                                                        </div>
                                                    </>
                                                ) : (
                                                    <div className="h-full flex flex-col items-center justify-center text-zinc-800 gap-4">
                                                        <div className="w-16 h-16 rounded-full border border-zinc-800 flex items-center justify-center">
                                                            <Code className="w-6 h-6 opacity-20" />
                                                        </div>
                                                        <div className="text-[10px] font-black uppercase tracking-[0.5em] opacity-50">Select Module</div>
                                                    </div>
                                                )}
                                            </div>
                                        </div>
                                    )
                                ) : (
                                    <div className="h-full w-full bg-black relative">
                                        {ws.previewUrl ?
                                            <iframe src={ws.previewUrl} className="h-full w-full border-none" />
                                            : (
                                                <div className="h-full w-full bg-[#050505] flex flex-col items-center justify-center gap-4">
                                                    <div className="w-8 h-8 border-2 border-zinc-800 border-t-zinc-400 rounded-full animate-spin" />
                                                    <div className="text-zinc-600 font-bold text-[10px] tracking-[0.3em] uppercase animate-pulse">Synchronizing Preview...</div>
                                                </div>
                                            )}
                                    </div>
                                )
                            ) : (
                                <div className="h-full w-full relative bg-black">
                                    <AgentStage
                                        logs={ws.logs}
                                        className="w-full h-full"
                                        agents={ws.agents}
                                        browserTestResults={ws.browserTestResults}
                                        agentLogs={ws.agentLogs}
                                    />
                                </div>
                            )}
                        </div>
                    </div>

                    {/* ===== RIGHT PANEL: Log Feed ===== */}
                    {ws.showIDE && ws.showLiveFeed && (
                        <div className="w-[20%] h-full animate-in slide-in-from-right duration-500 shrink-0 bg-zinc-950/50 backdrop-blur-md rounded-2xl border border-white/5 overflow-hidden">
                            <LogPanel logs={ws.logs} />
                        </div>
                    )}
                </div>

                {/* Studio Modals */}
                <StudioModals
                    showStudioConfirm={studio.showStudioConfirm}
                    showExitStudioConfirm={studio.showExitStudioConfirm}
                    onCancelStudio={() => studio.setShowStudioConfirm(false)}
                    onConfirmStudio={studio.confirmEnterStudio}
                    onCancelExit={() => studio.setShowExitStudioConfirm(false)}
                    onConfirmExit={studio.confirmExitStudio}
                />
            </main>

            {/* Full-Screen VS Code Overlay */}
            {ws.showFullScreenVSCode && ws.vscodeUrl && (
                <FullScreenVSCode
                    vscodeUrl={ws.vscodeUrl}
                    projectId={ws.projectId}
                    projectType={ws.projectType}
                    previewUrl={ws.previewUrl}
                    showWelcomeBanner={ws.showWelcomeBanner}
                    vsCodePort={ws.vsCodePort}
                    onClose={() => ws.setShowFullScreenVSCode(false)}
                    onDebug={actions.handleDebug}
                    onDocs={actions.handleGenerateDocs}
                    onDownload={actions.handleDownload}
                    onStop={actions.handleStop}
                    onDismissBanner={() => ws.setShowWelcomeBanner(false)}
                />
            )}
        </>
    )
}
