"use client"

import { socket } from "@/lib/socket"
import { authFetch } from "@/lib/auth"
import type { LogLevel } from "@/types/socket"
import type { BrowserTestReport, TestProgress } from "@/components/preview/BrowserTestResults"

interface UseWarRoomActionsProps {
    projectId: string | null
    addLog: (agent: string, message: string, type: LogLevel) => void
    setIsProcessing: (v: boolean) => void
    setLogs: React.Dispatch<React.SetStateAction<import("@/types/socket").LogEntry[]>>
    setShowIDE: (v: boolean) => void
    setFiles: React.Dispatch<React.SetStateAction<Record<string, string>>>
    setFileList: React.Dispatch<React.SetStateAction<string[]>>
    setSelectedFile: (v: string | null) => void
    selectedFile: string | null
    executionStatus: string
    setExecutionStatus: (v: 'idle' | 'running' | 'stopped' | 'error') => void
    setIsLoadingPreview: (v: boolean) => void
    setLoadingStage: (v: string) => void
    setShowPreview: (v: boolean) => void
    setVscodeUrl: (v: string | null) => void
    setSandboxId: (v: string | null) => void
    setPreviewUrl: (v: string | null) => void
    setExecutionLogs: React.Dispatch<React.SetStateAction<string>>
    setActiveTab: (v: 'codebase' | 'preview') => void
    setShowFullScreenVSCode: (v: boolean) => void
    setShowWelcomeBanner: (v: boolean) => void
    setBrowserTestResults: (v: BrowserTestReport | null) => void
    setBrowserTestRunning: (v: boolean) => void
    setBrowserTestProgress: (v: TestProgress | null) => void
}

/**
 * All API action handlers: execute, stop, debug, download,
 * generate docs, AI edit, delete file, start mission, fetch files.
 */
export function useWarRoomActions({
    projectId, addLog, setIsProcessing, setLogs, setShowIDE,
    setFiles, setFileList, setSelectedFile, selectedFile,
    setExecutionStatus, setIsLoadingPreview, setLoadingStage,
    setShowPreview, setVscodeUrl, setSandboxId, setPreviewUrl,
    setExecutionLogs, setActiveTab, setShowFullScreenVSCode,
    setShowWelcomeBanner, setBrowserTestResults, setBrowserTestRunning, setBrowserTestProgress,
}: UseWarRoomActionsProps) {
    const API_URL = process.env.NEXT_PUBLIC_BACKEND_URL || "http://localhost:8000"

    const fetchProjectFiles = async (id: string) => {
        try {
            const res = await authFetch(`/api/projects/${id}/files`)
            const data = await res.json()
            setFiles(data); setFileList(Object.keys(data).sort())
            if (Object.keys(data).length > 0) setSelectedFile(Object.keys(data).sort()[0])
        } catch { console.error('Failed to fetch files') }
    }

    const startMission = (prompt: string, techStack: string) => {
        if (!prompt.trim()) return
        setIsProcessing(true); setLogs([]); setShowIDE(false)
        socket.emit("start_mission", { prompt, tech_stack: techStack })
    }

    const handleExecute = async () => {
        if (!projectId) return
        setExecutionStatus('running')
        setIsLoadingPreview(true)
        setLoadingStage('Creating sandbox & starting dev server (takes 45-60 seconds)...')
        setShowPreview(true)
        addLog('SYSTEM', '🚀 Creating E2B cloud sandbox...', 'info')

        try {
            const res = await authFetch(`/api/execute/${projectId}`, { method: 'POST' })
            const data = await res.json()
            setIsLoadingPreview(false)

            if (data.status === 'error') {
                setExecutionStatus('error')
                setShowPreview(false)
                addLog('SYSTEM', data.message || 'Execution failed', 'error')
                if (data.logs) setExecutionLogs(data.logs)
                return
            }

            if (data.vscode_url) {
                setVscodeUrl(data.vscode_url)
                setSandboxId(data.sandbox_id || null)
                addLog('SYSTEM', `🖥️ VS Code: ${data.vscode_url}`, 'info')
            }

            if (data.embed_url || data.preview_url) {
                setPreviewUrl(data.embed_url || data.preview_url)
                setExecutionStatus('running')
                setExecutionLogs(data.logs || '')
                setActiveTab('preview')
                addLog('SYSTEM', `✅ ${data.message}`, 'success')
                addLog('SYSTEM', `🌐 Preview: ${data.preview_url}`, 'info')
            } else {
                setExecutionStatus('error')
                setShowPreview(false)
                addLog('SYSTEM', 'No preview URL received', 'error')
            }
        } catch {
            setExecutionStatus('error')
            setIsLoadingPreview(false)
            setShowPreview(false)
            addLog('SYSTEM', 'Failed to connect to execution service', 'error')
        }
    }

    const handleStop = async () => {
        if (!projectId) return

        addLog('SYSTEM', '🔄 Syncing files before shutdown...', 'info')
        try {
            try {
                await authFetch(`/api/studio/${projectId}/sync`, { method: 'POST' })
                addLog('SYSTEM', '✅ Files synced.', 'success')
            } catch {
                addLog('SYSTEM', '⚠️ Sync failed, stopping anyway...', 'warning')
            }

            try {
                try {
                    await authFetch(`/api/vscode/stop/${projectId}`, { method: 'POST' })
                } catch {
                    await authFetch(`/api/stop/${projectId}`, { method: 'POST' })
                }
                setExecutionStatus('stopped')
                setShowPreview(false)
                setShowFullScreenVSCode(false)
                setShowWelcomeBanner(false)
                setPreviewUrl(null)
                setVscodeUrl(null)
                setSandboxId(null)
                setActiveTab('codebase')
                addLog('SYSTEM', '⏹️ Studio Mode stopped', 'warning')
            } catch {
                addLog('SYSTEM', 'Failed to stop execution', 'error')
            }
        } catch {
            console.error('Failed to stop studio')
        }
    }

    const handleDebug = async () => {
        if (!projectId) return
        addLog('TESTER', 'Analyzing execution logs...', 'info')
        try {
            const res = await authFetch(`/api/debug/${projectId}`, { method: 'POST' })
            const data = await res.json()
            if (data.issues_found?.length > 0) {
                data.issues_found.forEach((issue: string) => addLog('TESTER', `Issue: ${issue}`, 'warning'))
                data.suggestions?.forEach((s: string) => addLog('TESTER', `Suggestion: ${s}`, 'info'))
            } else {
                addLog('TESTER', 'No issues detected in logs', 'success')
            }
        } catch {
            addLog('SYSTEM', 'Debug analysis failed', 'error')
        }
    }

    const handleDownload = async () => {
        if (!projectId) return
        window.open(`${API_URL}/api/projects/${projectId}/download`, '_blank')
        addLog('SYSTEM', 'Download started', 'success')
    }

    const handleGenerateDocs = async () => {
        if (!projectId) return
        addLog('DOCUMENTER', 'Generating README.md...', 'info')
        try {
            const res = await authFetch(`/api/generate-docs/${projectId}`, { method: 'POST' })
            const data = await res.json()
            if (data.status === 'generated') {
                addLog('DOCUMENTER', 'README.md generated successfully', 'success')
                fetchProjectFiles(projectId)
            }
        } catch {
            addLog('SYSTEM', 'Documentation generation failed', 'error')
        }
    }

    const handleAIEdit = async () => {
        if (!projectId || !selectedFile) return
        const instruction = window.prompt('What would you like to change in this file?')
        if (!instruction) return

        addLog('SYSTEM', 'AI editing file...', 'info')
        try {
            const res = await authFetch(`/api/update-file-ai/${projectId}`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ file_path: selectedFile, instruction })
            })
            const data = await res.json()
            if (data.status === 'success') {
                setFiles(prev => ({ ...prev, [selectedFile]: data.updated_content }))
                addLog('SYSTEM', `File updated: ${selectedFile}`, 'success')
            }
        } catch {
            addLog('SYSTEM', 'AI edit failed', 'error')
        }
    }

    const handleDeleteFile = async (path: string) => {
        if (!projectId) return
        try {
            const res = await authFetch(`/api/projects/${projectId}/files?path=${encodeURIComponent(path)}`, {
                method: 'DELETE'
            })
            if (res.ok) {
                addLog('SYSTEM', `Deleted file: ${path}`, 'success')
                setFiles(prev => {
                    const next = { ...prev }
                    delete next[path]
                    return next
                })
                setFileList(prev => prev.filter(p => p !== path))
                if (selectedFile === path) setSelectedFile(null)
            } else {
                addLog('SYSTEM', 'Failed to delete file', 'error')
            }
        } catch {
            addLog('SYSTEM', 'Error deleting file', 'error')
        }
    }

    const handleRunBrowserTest = () => {
        if (!projectId) return
        setBrowserTestResults(null)
        setBrowserTestRunning(true)
        setBrowserTestProgress({ phase: 'starting', message: 'Initializing…' })
        addLog('SYSTEM', '🧪 Running browser tests…', 'info')
        socket.emit('run_preview_browser_test', {
            project_id: projectId,
            validation_level: 'standard',
        })
    }

    const handleSendToFix = (errors: unknown[]) => {
        if (!projectId) return
        addLog('SYSTEM', `🔄 Sending ${errors.length} errors to self-healing…`, 'info')
        socket.emit('send_to_fix', {
            project_id: projectId,
            errors: errors,
        })
    }

    const handleClearBrowserTest = () => {
        setBrowserTestResults(null)
        setBrowserTestProgress(null)
        setBrowserTestRunning(false)
    }

    return {
        fetchProjectFiles, startMission, handleExecute, handleStop,
        handleDebug, handleDownload, handleGenerateDocs, handleAIEdit,
        handleDeleteFile, handleRunBrowserTest, handleSendToFix, handleClearBrowserTest,
    }
}
