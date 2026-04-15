"use client"

import { useState } from "react"
import type { LogLevel } from "@/types/socket"

interface UseStudioModeProps {
    projectId: string | null
    executionStatus: string
    vscodeUrl: string | null
    addLog: (agent: string, message: string, type: LogLevel) => void
    setShowIDE: (v: boolean) => void
    setActiveTab: (v: 'codebase' | 'preview') => void
    setShowFullScreenVSCode: (v: boolean) => void
    handleExecute: () => Promise<void>
}

interface UseStudioModeReturn {
    appMode: 'preview' | 'studio'
    setAppMode: (v: 'preview' | 'studio') => void
    showStudioConfirm: boolean
    setShowStudioConfirm: (v: boolean) => void
    showExitStudioConfirm: boolean
    setShowExitStudioConfirm: (v: boolean) => void
    handleEnterStudio: () => void
    confirmEnterStudio: () => Promise<void>
    handleExitStudio: () => void
    confirmExitStudio: () => Promise<void>
}

/**
 * Manages the studio mode enter/exit confirmation flow.
 */
export function useStudioMode({
    projectId, executionStatus, vscodeUrl, addLog,
    setShowIDE, setActiveTab, setShowFullScreenVSCode, handleExecute,
}: UseStudioModeProps): UseStudioModeReturn {
    const [appMode, setAppMode] = useState<'preview' | 'studio'>('preview')
    const [showStudioConfirm, setShowStudioConfirm] = useState(false)
    const [showExitStudioConfirm, setShowExitStudioConfirm] = useState(false)

    const handleEnterStudio = () => {
        setShowStudioConfirm(true)
    }

    const confirmEnterStudio = async () => {
        setShowStudioConfirm(false)

        if (!projectId) {
            addLog('SYSTEM', '⚠️ No project loaded. Generate a project first.', 'error')
            return
        }

        if (executionStatus === 'running' && vscodeUrl) {
            setAppMode('studio')
            addLog('SYSTEM', '🖥️ Switching to Studio Mode. Agents still active in background.', 'info')
            setShowIDE(true)
            setActiveTab('preview')
            return
        }

        addLog('SYSTEM', '🚀 Starting Studio Mode (requires E2B)...', 'info')
        setAppMode('studio')
        await handleExecute()
    }

    const handleExitStudio = () => {
        setShowExitStudioConfirm(true)
    }

    const confirmExitStudio = async () => {
        setAppMode('preview')
        setShowExitStudioConfirm(false)
        setShowFullScreenVSCode(false)
        addLog('SYSTEM', '✅ Returned to Preview Mode. Agents active.', 'success')
    }

    return {
        appMode, setAppMode,
        showStudioConfirm, setShowStudioConfirm,
        showExitStudioConfirm, setShowExitStudioConfirm,
        handleEnterStudio, confirmEnterStudio,
        handleExitStudio, confirmExitStudio,
    }
}
