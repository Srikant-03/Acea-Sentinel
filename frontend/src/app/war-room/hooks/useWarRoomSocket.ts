"use client"

import { useEffect, useState } from "react"
import { socket } from "@/lib/socket"
import { authFetch, getToken } from "@/lib/auth"
import type { AgentState } from "@/lib/events"
import type {
    AgentLog,
    AgentStatusUpdate,
    MissionComplete,
    CheckpointSaved,
    LogEntry,
    LogLevel
} from "@/types/socket"
import type { BrowserTestReport, TestProgress } from "@/components/preview/BrowserTestResults"

// Local type matching StatusPanel's expected prop type
export type AgentStatusValue = "idle" | "running" | "success" | "error"
export type AgentsRecord = Record<string, AgentStatusValue>

interface UseWarRoomSocketReturn {
    // Core state
    logs: LogEntry[]
    agents: AgentsRecord
    projectId: string | null
    setProjectId: (id: string | null) => void
    isProcessing: boolean
    setIsProcessing: (v: boolean) => void
    files: Record<string, string>
    setFiles: React.Dispatch<React.SetStateAction<Record<string, string>>>
    fileList: string[]
    setFileList: React.Dispatch<React.SetStateAction<string[]>>

    // Execution state
    executionStatus: 'idle' | 'running' | 'stopped' | 'error'
    setExecutionStatus: (v: 'idle' | 'running' | 'stopped' | 'error') => void
    executionLogs: string
    setExecutionLogs: React.Dispatch<React.SetStateAction<string>>
    showPreview: boolean
    setShowPreview: (v: boolean) => void
    previewUrl: string | null
    setPreviewUrl: (v: string | null) => void
    vscodeUrl: string | null
    setVscodeUrl: (v: string | null) => void
    sandboxId: string | null
    setSandboxId: (v: string | null) => void
    previewTechStack: string
    isLoadingPreview: boolean
    setIsLoadingPreview: (v: boolean) => void
    loadingStage: string
    setLoadingStage: (v: string) => void

    // VS Code state
    showFullScreenVSCode: boolean
    setShowFullScreenVSCode: (v: boolean) => void
    showWelcomeBanner: boolean
    setShowWelcomeBanner: (v: boolean) => void
    projectType: string
    vsCodePort: number
    timeoutSeconds: number

    // Dashboard state
    states: AgentState[]
    currentStateIdx: number
    setCurrentStateIdx: (v: number) => void
    metricsData: Record<string, number>

    // Browser test state
    browserTestResults: BrowserTestReport | null
    setBrowserTestResults: (v: BrowserTestReport | null) => void
    browserTestProgress: TestProgress | null
    setBrowserTestProgress: (v: TestProgress | null) => void
    browserTestRunning: boolean
    setBrowserTestRunning: (v: boolean) => void

    // Agent thinking history
    agentLogs: Record<string, string[]>

    // Helpers
    addLog: (agent: string, message: string, type: LogLevel) => void

    // UI state
    showIDE: boolean
    setShowIDE: (v: boolean) => void
    activeTab: 'codebase' | 'preview'
    setActiveTab: (v: 'codebase' | 'preview') => void
    showLiveFeed: boolean
    setShowLiveFeed: (v: boolean) => void
    mounted: boolean
}

/**
 * Manages all Socket.IO connections, event handlers, and the core
 * state variables they update. This is the single source of truth
 * for real-time data flowing from the ACEA backend.
 */
export function useWarRoomSocket(): UseWarRoomSocketReturn {
    // --- CORE STATE ---
    const [logs, setLogs] = useState<LogEntry[]>([])
    const [agents, setAgents] = useState<AgentsRecord>({
        ARCHITECT: "idle", VIRTUOSO: "idle", SENTINEL: "idle",
        ORACLE: "idle", WATCHER: "idle", ADVISOR: "idle",
        BROWSER_VALIDATOR: "idle"
    })
    const [isProcessing, setIsProcessing] = useState(false)
    const [projectId, setProjectId] = useState<string | null>(null)
    const [files, setFiles] = useState<Record<string, string>>({})
    const [fileList, setFileList] = useState<string[]>([])

    // --- EXECUTION STATE ---
    const [executionStatus, setExecutionStatus] = useState<'idle' | 'running' | 'stopped' | 'error'>('idle')
    const [executionLogs, setExecutionLogs] = useState<string>('')
    const [showPreview, setShowPreview] = useState(false)
    const [previewUrl, setPreviewUrl] = useState<string | null>(null)
    const [vscodeUrl, setVscodeUrl] = useState<string | null>(null)
    const [sandboxId, setSandboxId] = useState<string | null>(null)
    const [previewTechStack, setPreviewTechStack] = useState<string>('')
    const [isLoadingPreview, setIsLoadingPreview] = useState(false)
    const [loadingStage, setLoadingStage] = useState<string>('Creating sandbox...')

    // --- VS Code state ---
    const [showFullScreenVSCode, setShowFullScreenVSCode] = useState(false)
    const [showWelcomeBanner, setShowWelcomeBanner] = useState(false)
    const [projectType, setProjectType] = useState<string>('')
    const [vsCodePort, setVsCodePort] = useState<number>(3000)
    const [timeoutSeconds, setTimeoutSeconds] = useState<number>(0)

    // --- DASHBOARD STATE ---
    const [states, setStates] = useState<AgentState[]>([])
    const [currentStateIdx, setCurrentStateIdx] = useState<number>(-1)
    const [metricsData, setMetricsData] = useState<Record<string, number>>({})

    // --- BROWSER TEST STATE ---
    const [browserTestResults, setBrowserTestResults] = useState<BrowserTestReport | null>(null)
    const [browserTestProgress, setBrowserTestProgress] = useState<TestProgress | null>(null)
    const [browserTestRunning, setBrowserTestRunning] = useState(false)

    // --- AGENT THINKING ---
    const [agentLogs, setAgentLogs] = useState<Record<string, string[]>>({})

    // --- UI STATE ---
    const [activeTab, setActiveTab] = useState<'codebase' | 'preview'>('codebase')
    const [showLiveFeed, setShowLiveFeed] = useState(true)
    const [showIDE, setShowIDE] = useState(false)
    const [mounted, setMounted] = useState(false)

    // --- HELPERS ---
    const addLog = (agent: string, message: string, type: LogLevel) => {
        const uniqueId = `${Date.now()}-${Math.random()}`
        setLogs(prev => {
            const entry: LogEntry = { id: uniqueId, agent, message, timestamp: new Date(), type }
            return [...prev.slice(-49), entry]
        })
        setAgentLogs(prev => ({
            ...prev,
            [agent]: [...(prev[agent] || []).slice(-19), message]
        }))
    }

    // Backend URL
    const API_URL = process.env.NEXT_PUBLIC_BACKEND_URL || "http://localhost:8000"

    const fetchProjectFiles = async (id: string) => {
        try {
            const res = await authFetch(`/api/projects/${id}/files`)
            const data = await res.json()
            setFiles(data); setFileList(Object.keys(data).sort())
            if (Object.keys(data).length > 0) setSelectedFileFromList(Object.keys(data).sort()[0])
        } catch (e) { console.error(e) }
    }

    // Helper to set first file (doesn't need external state)
    const setSelectedFileFromList = (_file: string) => {
        // This is handled by the page component via files state
    }

    // --- SOCKET EFFECT ---
    useEffect(() => {
        setMounted(true)
        socket.connect()

        socket.on("connect", () => addLog("SYSTEM", "Connected to ACEA Core Uplink", "success"))
        socket.on("agent_log", (data: AgentLog) => addLog(data.agent_name, data.message, "info"))
        socket.on("agent_status", (data: AgentStatusUpdate) => setAgents((prev: AgentsRecord) => ({ ...prev, [data.agent_name]: data.status as AgentStatusValue })))
        socket.on("mission_accepted", (data: { project_id: string }) => setProjectId(data.project_id))
        socket.on("mission_complete", (data: MissionComplete) => {
            setIsProcessing(false)
            if (data.project_id) {
                setProjectId(data.project_id)
                fetchProjectFiles(data.project_id)
                setShowIDE(true)
                setActiveTab('preview')
            }
        })
        socket.on("generation_started", (data: { file_list: string[] }) => {
            setFileList(data.file_list); setShowIDE(true)
        })
        socket.on("file_generated", (data: { path: string, content: string }) => {
            setFiles(prev => ({ ...prev, [data.path]: data.content }))
        })

        // Dashboard events
        socket.on("state_update", (data: { state: AgentState }) => {
            setStates(prev => [...prev, data.state])
            setCurrentStateIdx(prev => prev + 1)
        })
        socket.on("metrics", (data: { data: Record<string, number> }) => {
            setMetricsData(data.data)
        })
        socket.on("artifact_report", (data: { name: string }) => {
            addLog("SYSTEM", `New Artifact: ${data.name}`, "success")
        })
        socket.on("checkpoint_saved", (_data: CheckpointSaved) => {
            // Optional: visual indicator of auto-save
        })
        socket.on("execution_log", (data: { log?: string }) => {
            if (data.log) {
                setExecutionLogs(prev => prev + data.log + "\n")
            }
        })
        socket.on("thought_signature", (data: { agent?: string; thought?: string }) => {
            if (data.agent && data.thought) {
                addLog(data.agent, `💭 ${data.thought}`, "info")
            }
        })

        // VS Code events
        socket.on("vscode_ready", (data: { vscode_url: string; preview_url: string; sandbox_id: string; project_type?: string; port?: number; timeout?: number }) => {
            setVscodeUrl(data.vscode_url)
            setPreviewUrl(data.preview_url)
            setSandboxId(data.sandbox_id)
            setProjectType(data.project_type || 'unknown')
            setVsCodePort(data.port || 3000)
            setShowFullScreenVSCode(false)
            setShowWelcomeBanner(true)
            setExecutionStatus('running')
            setIsLoadingPreview(false)
            if (data.timeout) setTimeoutSeconds(data.timeout)
            setShowIDE(true)
            setActiveTab('preview')
            addLog('SYSTEM', `✅ Studio Ready! Preview: ${data.preview_url}`, 'success')
        })
        socket.on("vscode_error", (data: { error: string }) => {
            addLog('SYSTEM', `⚠️ VS Code setup failed: ${data.error}`, 'error')
            setIsLoadingPreview(false)
        })
        socket.on("preview_ready", (data: { url?: string }) => {
            if (data.url) {
                setPreviewUrl(data.url)
                setShowPreview(true)
                setShowIDE(true)
                setActiveTab('preview')
                addLog('SYSTEM', `🌐 Preview ready at ${data.url}`, 'success')
            }
        })

        // Browser test events
        socket.on("preview_test_progress", (data: TestProgress) => {
            setBrowserTestProgress(data)
            if (data.phase === 'starting' || data.phase === 'validating') {
                setBrowserTestRunning(true)
                setAgents((prev: AgentsRecord) => ({ ...prev, BROWSER_VALIDATOR: 'working' as AgentStatusValue }))
            }
        })
        socket.on("preview_test_complete", (data: BrowserTestReport) => {
            setBrowserTestResults(data)
            setBrowserTestRunning(false)
            setBrowserTestProgress(null)
            const status = data.overall_status || 'UNKNOWN'
            const agentStatus = (status === 'ERROR' || status === 'FAIL') ? 'error' : 'success'
            setAgents((prev: AgentsRecord) => ({ ...prev, BROWSER_VALIDATOR: agentStatus as AgentStatusValue }))
            addLog('BROWSER_TEST', `Browser test complete: ${status} (${data.total_issues || 0} issues)`, status === 'ERROR' || status === 'FAIL' ? 'error' : 'success')
        })

        // Timer countdown
        const timerInterval = setInterval(() => {
            setTimeoutSeconds(prev => prev > 0 ? prev - 1 : 0)
        }, 1000)

        return () => {
            clearInterval(timerInterval)
            socket.off("connect")
            socket.off("agent_log")
            socket.off("agent_status")
            socket.off("mission_accepted")
            socket.off("mission_complete")
            socket.off("generation_started")
            socket.off("file_generated")
            socket.off("vscode_ready")
            socket.off("vscode_error")
            socket.off("preview_ready")
            socket.off("state_update")
            socket.off("metrics")
            socket.off("artifact_report")
            socket.off("checkpoint_saved")
            socket.off("execution_log")
            socket.off("thought_signature")
            socket.off("preview_test_progress")
            socket.off("preview_test_complete")
            socket.disconnect()
        }
    }, [])

    return {
        logs, agents, projectId, setProjectId, isProcessing, setIsProcessing,
        files, setFiles, fileList, setFileList,
        executionStatus, setExecutionStatus, executionLogs, setExecutionLogs,
        showPreview, setShowPreview, previewUrl, setPreviewUrl,
        vscodeUrl, setVscodeUrl, sandboxId, setSandboxId,
        previewTechStack, isLoadingPreview, setIsLoadingPreview,
        loadingStage, setLoadingStage,
        showFullScreenVSCode, setShowFullScreenVSCode,
        showWelcomeBanner, setShowWelcomeBanner,
        projectType, vsCodePort, timeoutSeconds,
        states, currentStateIdx, setCurrentStateIdx, metricsData,
        browserTestResults, setBrowserTestResults,
        browserTestProgress, setBrowserTestProgress,
        browserTestRunning, setBrowserTestRunning,
        agentLogs, addLog,
        showIDE, setShowIDE, activeTab, setActiveTab,
        showLiveFeed, setShowLiveFeed, mounted,
    }
}
