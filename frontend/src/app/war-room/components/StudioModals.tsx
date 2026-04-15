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
                <div className="fixed inset-0 z-[100] flex items-center justify-center bg-black/80 backdrop-blur-sm animate-in fade-in duration-200">
                    <div className="bg-[#09090b] border border-purple-500/30 p-8 rounded-2xl max-w-md w-full shadow-[0_0_50px_rgba(168,85,247,0.2)]">
                        <h3 className="text-xl font-orbitron font-bold text-white mb-4 flex items-center gap-3">
                            <Monitor className="w-6 h-6 text-purple-400" />
                            ENTER STUDIO MODE
                        </h3>
                        <div className="space-y-4 text-zinc-400 text-sm leading-relaxed">
                            <p>You are about to assume <span className="text-white font-bold">Manual Authority</span>.</p>
                            <ul className="space-y-2 border-l-2 border-purple-500/20 pl-4 my-4">
                                <li className="flex items-start gap-2">
                                    <span className="text-purple-400 mt-0.5">⚠️</span>
                                    <span>Autonomous agents will be <strong>PAUSED</strong>.</span>
                                </li>
                                <li className="flex items-start gap-2">
                                    <span className="text-purple-400 mt-0.5">🛡️</span>
                                    <span>Self-healing guardrails are <strong>DISABLED</strong>.</span>
                                </li>
                                <li className="flex items-start gap-2">
                                    <span className="text-purple-400 mt-0.5">💸</span>
                                    <span>Session costs may increase due to desktop streaming.</span>
                                </li>
                            </ul>
                            <p>Are you sure you want to proceed?</p>
                        </div>
                        <div className="flex justify-end gap-3 mt-8">
                            <button
                                onClick={onCancelStudio}
                                className="px-4 py-2 text-zinc-400 hover:text-white font-orbitron text-xs tracking-wider transition-colors"
                            >
                                CANCEL
                            </button>
                            <button
                                onClick={onConfirmStudio}
                                className="px-6 py-2 bg-purple-600 hover:bg-purple-500 text-white rounded-lg font-orbitron text-xs font-bold tracking-wider shadow-lg hover:shadow-purple-500/20 transition-all"
                            >
                                CONFIRM ACCESS
                            </button>
                        </div>
                    </div>
                </div>
            )}

            {/* Exit Studio Confirmation */}
            {showExitStudioConfirm && (
                <div className="fixed inset-0 z-[100] flex items-center justify-center bg-black/80 backdrop-blur-sm animate-in fade-in duration-200">
                    <div className="bg-[#09090b] border border-blue-500/30 p-8 rounded-2xl max-w-md w-full shadow-[0_0_50px_rgba(59,130,246,0.2)]">
                        <h3 className="text-xl font-orbitron font-bold text-white mb-4 flex items-center gap-3">
                            <Shield className="w-6 h-6 text-blue-400" />
                            RETURN TO PREVIEW
                        </h3>
                        <p className="text-zinc-400 text-sm mb-6 leading-relaxed">
                            Returning to Preview Mode will <strong>terminate</strong> the desktop session and <strong>resume</strong> autonomous agents.
                            <br /><br />
                            Ensure all manual changes are saved.
                        </p>
                        <div className="flex justify-end gap-3 mt-8">
                            <button
                                onClick={onCancelExit}
                                className="px-4 py-2 text-zinc-400 hover:text-white font-orbitron text-xs tracking-wider transition-colors"
                            >
                                STAY IN STUDIO
                            </button>
                            <button
                                onClick={onConfirmExit}
                                className="px-6 py-2 bg-blue-600 hover:bg-blue-500 text-white rounded-lg font-orbitron text-xs font-bold tracking-wider shadow-lg hover:shadow-blue-500/20 transition-all"
                            >
                                RESUME AGENTS
                            </button>
                        </div>
                    </div>
                </div>
            )}
        </>
    )
}
