"use client"

import { Monitor, Shield } from "lucide-react"

interface StudioModalsProps {
    showStudioConfirm: boolean
    showExitStudioConfirm: boolean
    onCancelStudio: () => void
    onConfirmStudio: () => void
    onCancelExit: () => void
    onConfirmExit: () => void
}

/**
 * Studio Mode enter/exit confirmation dialog modals.
 */
export function StudioModals({
    showStudioConfirm, showExitStudioConfirm,
    onCancelStudio, onConfirmStudio,
    onCancelExit, onConfirmExit,
}: StudioModalsProps) {
    return (
        <>
            {/* Enter Studio Confirmation */}
            {showStudioConfirm && (
                <div className="fixed inset-0 z-[100] flex items-center justify-center bg-black/60 backdrop-blur-md animate-in fade-in duration-200">
                    <div className="bg-[#0e0e11] border border-white/10 p-8 rounded-xl max-w-[420px] w-full shadow-2xl">
                        <h3 className="text-[13px] font-orbitron font-bold text-zinc-100 mb-5 flex items-center gap-3 tracking-widest uppercase">
                            <Monitor className="w-5 h-5 text-purple-400/80" />
                            Enable Studio Mode
                        </h3>
                        <div className="space-y-4 text-zinc-400 text-xs leading-relaxed">
                            <p>You are about to assume <span className="text-zinc-200 font-semibold">Manual Authority</span> over the codebase.</p>
                            
                            <div className="bg-[#141418] border border-white/5 rounded-lg p-4 my-4 flex flex-col gap-3">
                                <div className="flex items-start gap-3">
                                    <div className="w-1.5 h-1.5 rounded-full bg-amber-500/80 mt-1.5 shadow-[0_0_8px_rgba(245,158,11,0.5)]" />
                                    <p>Autonomous agents will be <strong className="text-zinc-300 font-medium tracking-wide">PAUSED</strong></p>
                                </div>
                                <div className="flex items-start gap-3">
                                    <div className="w-1.5 h-1.5 rounded-full bg-red-500/80 mt-1.5 shadow-[0_0_8px_rgba(239,68,68,0.5)]" />
                                    <p>Self-healing guardrails are <strong className="text-zinc-300 font-medium tracking-wide">DISABLED</strong></p>
                                </div>
                                <div className="flex items-start gap-3">
                                    <div className="w-1.5 h-1.5 rounded-full bg-cyan-500/80 mt-1.5 shadow-[0_0_8px_rgba(6,182,212,0.5)]" />
                                    <p>Streaming costs may apply</p>
                                </div>
                            </div>
                            
                            <p className="text-zinc-500 pt-2">Are you sure you want to proceed?</p>
                        </div>
                        <div className="flex justify-end gap-3 mt-8">
                            <button
                                onClick={onCancelStudio}
                                className="px-5 py-2.5 text-zinc-500 hover:text-zinc-300 font-orbitron text-[10px] uppercase tracking-widest transition-colors"
                            >
                                Cancel
                            </button>
                            <button
                                onClick={onConfirmStudio}
                                className="px-5 py-2.5 bg-purple-500/10 hover:bg-purple-500/20 text-purple-400 border border-purple-500/20 hover:border-purple-500/40 rounded-lg font-orbitron text-[10px] uppercase font-bold tracking-widest transition-all"
                            >
                                Confirm Access
                            </button>
                        </div>
                    </div>
                </div>
            )}

            {/* Exit Studio Confirmation */}
            {showExitStudioConfirm && (
                <div className="fixed inset-0 z-[100] flex items-center justify-center bg-black/60 backdrop-blur-md animate-in fade-in duration-200">
                    <div className="bg-[#0e0e11] border border-white/10 p-8 rounded-xl max-w-[420px] w-full shadow-2xl">
                        <h3 className="text-[13px] font-orbitron font-bold text-zinc-100 mb-5 flex items-center gap-3 tracking-widest uppercase">
                            <Shield className="w-5 h-5 text-zinc-400" />
                            Return to Platform
                        </h3>
                        <div className="text-zinc-400 text-xs leading-relaxed">
                            <p>Returning to Codebase Mode will <strong className="text-zinc-200">terminate</strong> the desktop session and <strong className="text-zinc-200">resume</strong> autonomous agents.</p>
                            <div className="bg-amber-500/10 border border-amber-500/20 rounded-lg p-3 my-5 text-amber-500/90 text-[11px] font-mono tracking-wide">
                                ⚠️ ENSURE MANUAL CHANGES ARE SAVED.
                            </div>
                        </div>
                        <div className="flex justify-end gap-3 mt-8">
                            <button
                                onClick={onCancelExit}
                                className="px-5 py-2.5 text-zinc-500 hover:text-zinc-300 font-orbitron text-[10px] uppercase tracking-widest transition-colors"
                            >
                                Stay in Studio
                            </button>
                            <button
                                onClick={onConfirmExit}
                                className="px-5 py-2.5 bg-white/5 hover:bg-white/10 text-zinc-300 border border-white/10 rounded-lg font-orbitron text-[10px] uppercase font-bold tracking-widest transition-all"
                            >
                                Resume Agents
                            </button>
                        </div>
                    </div>
                </div>
            )}
        </>
    )
}
