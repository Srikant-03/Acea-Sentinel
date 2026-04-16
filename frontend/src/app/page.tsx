"use client"

import { useState, useEffect } from "react"
import { useRouter } from "next/navigation"
import dynamic from 'next/dynamic';
import { motion, AnimatePresence } from "framer-motion"
import { signIn } from "next-auth/react"
import { Shield, User, Lock, ArrowRight, UserPlus, LogIn } from "lucide-react"
import { Button } from "@/components/ui/button"

const Spline = dynamic(() => import('@splinetool/react-spline'), {
  ssr: false,
  loading: () => <div className="w-full h-full bg-slate-950 animate-pulse" />,
});

const API_URL = process.env.NEXT_PUBLIC_BACKEND_URL || "http://localhost:8000"

export default function Home() {
  const router = useRouter()
  const [mode, setMode] = useState<"landing" | "login" | "register">("landing")
  const [username, setUsername] = useState("")
  const [password, setPassword] = useState("")
  const [confirmPassword, setConfirmPassword] = useState("")
  const [error, setError] = useState("")
  const [loading, setLoading] = useState(false)
  const [success, setSuccess] = useState("")

  // Auto-redirect if already authenticated
  useEffect(() => {
    const checkSession = async () => {
      try {
        const res = await fetch("/api/auth/session", { cache: "no-store" })
        const session = await res.json()
        if (session?.user) {
          router.push("/war-room")
        }
      } catch {
        // Ignore session check failures on initial load.
      }
    }
    checkSession()
  }, [router])

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault()
    setError("")
    setLoading(true)

    try {
      const result = await signIn("credentials", {
        username,
        password,
        redirect: false,
      })

      if (!result?.ok) {
        throw new Error("Invalid username or password")
      }

      router.push("/war-room")
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Login failed")
    } finally {
      setLoading(false)
    }
  }

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault()
    setError("")

    if (password !== confirmPassword) {
      setError("Passwords do not match")
      return
    }
    if (password.length < 4) {
      setError("Password must be at least 4 characters")
      return
    }

    setLoading(true)

    try {
      const res = await fetch(`${API_URL}/api/auth/register`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username, password }),
      })

      if (!res.ok) {
        const data = await res.json()
        throw new Error(data.detail || "Registration failed")
      }

      setSuccess("Account created! Redirecting to login...")
      setPassword("")
      setConfirmPassword("")
      setTimeout(() => {
        setMode("login")
        setSuccess("")
      }, 1500)
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Registration failed")
    } finally {
      setLoading(false)
    }
  }

  return (
    <main className="min-h-screen bg-slate-950 text-white flex flex-col relative overflow-hidden font-sans">
      {/* Background Spline Layer */}
      <div className="fixed inset-0 z-0 scale-150 pt-20">
        <Spline
          scene="https://prod.spline.design/9aAmTJ1E85P0eEl6/scene.splinecode"
          className="w-full h-full"
        />
      </div>

      {/* Content Overlay */}
      <div className="relative z-10 flex flex-col min-h-screen pointer-events-none">
        <div className="flex-1 flex flex-col items-center justify-center p-8 text-center">
          <AnimatePresence mode="wait">
            {mode === "landing" && (
              <motion.div
                key="landing"
                initial={{ y: 20, opacity: 0 }}
                animate={{ y: 0, opacity: 1 }}
                exit={{ y: -20, opacity: 0 }}
                transition={{ duration: 0.5 }}
                className="pointer-events-auto max-w-4xl mx-auto"
              >
                <h1 className="text-7xl md:text-8xl text-slate-300 tracking-tight mb-2 font-orbitron font-bold [text-shadow:1px_0_0_rgba(203,213,225,0.4),-1px_0_0_rgba(203,213,225,0.4),0_1px_0_rgba(203,213,225,0.4),0_-1px_0_rgba(203,213,225,0.4)] drop-shadow-[0_0_15px_rgba(255,255,255,0.1)]">
                  ACEA
                </h1>

                <p className="text-2xl md:text-3xl text-slate-400 max-w-2xl mx-auto mb-12 font-orbitron tracking-wide leading-relaxed drop-shadow-md">
                  Code that debugs itself
                </p>

                <div className="flex gap-6 justify-center">
                  <Button
                    size="lg"
                    onClick={() => setMode("login")}
                    className="h-12 px-8 text-sm font-bold tracking-widest bg-slate-800/80 hover:bg-slate-700 text-slate-200 shadow-[0_0_20px_rgba(255,255,255,0.1)] border border-slate-600/30 rounded-full transition-all hover:scale-105 font-orbitron uppercase backdrop-blur-sm"
                  >
                    <LogIn className="w-4 h-4 mr-2" />
                    Sign In
                  </Button>
                  <Button
                    size="lg"
                    onClick={() => setMode("register")}
                    className="h-12 px-8 text-sm font-bold tracking-widest bg-transparent hover:bg-slate-800/50 text-slate-400 hover:text-slate-200 border border-slate-700/50 rounded-full transition-all hover:scale-105 font-orbitron uppercase backdrop-blur-sm"
                  >
                    <UserPlus className="w-4 h-4 mr-2" />
                    Register
                  </Button>
                </div>
              </motion.div>
            )}

            {(mode === "login" || mode === "register") && (
              <motion.div
                key={mode}
                initial={{ y: 30, opacity: 0, scale: 0.95 }}
                animate={{ y: 0, opacity: 1, scale: 1 }}
                exit={{ y: -20, opacity: 0, scale: 0.95 }}
                transition={{ duration: 0.4, ease: "easeOut" }}
                className="pointer-events-auto w-full max-w-md mx-auto"
              >
                {/* Glass Card */}
                <div className="relative bg-slate-900/60 backdrop-blur-xl border border-slate-700/40 rounded-2xl p-8 shadow-[0_0_60px_rgba(0,0,0,0.5)]">
                  {/* Scan line effect */}
                  <div className="absolute inset-0 overflow-hidden rounded-2xl pointer-events-none">
                    <div className="absolute w-full h-[1px] bg-gradient-to-r from-transparent via-blue-500/20 to-transparent animate-scan" />
                  </div>

                  {/* Header */}
                  <div className="text-center mb-8">
                    <div className="inline-flex items-center justify-center w-14 h-14 rounded-xl bg-slate-800/80 border border-slate-600/30 mb-4 shadow-[0_0_20px_rgba(100,116,139,0.15)]">
                      <Shield className="w-7 h-7 text-slate-400" />
                    </div>
                    <h2 className="text-2xl font-orbitron font-bold text-slate-200 tracking-wide">
                      {mode === "login" ? "ACCESS TERMINAL" : "CREATE IDENTITY"}
                    </h2>
                    <p className="text-sm text-slate-500 mt-1 font-mono tracking-wide">
                      {mode === "login" ? "Authenticate to continue" : "Initialize new operator profile"}
                    </p>
                  </div>

                  {/* Form */}
                  <form onSubmit={mode === "login" ? handleLogin : handleRegister} className="space-y-5">
                    {/* Username */}
                    <div className="relative group">
                      <User className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500 group-focus-within:text-slate-300 transition-colors" />
                      <input
                        id="auth-username"
                        type="text"
                        value={username}
                        onChange={(e) => { setUsername(e.target.value); setError("") }}
                        placeholder="Username"
                        required
                        autoComplete="username"
                        className="w-full pl-10 pr-4 py-3 bg-slate-800/60 border border-slate-700/50 rounded-lg text-slate-200 placeholder-slate-600 font-mono text-sm focus:outline-none focus:border-slate-500 focus:bg-slate-800/80 focus:shadow-[0_0_15px_rgba(100,116,139,0.1)] transition-all"
                      />
                    </div>

                    {/* Password */}
                    <div className="relative group">
                      <Lock className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500 group-focus-within:text-slate-300 transition-colors" />
                      <input
                        id="auth-password"
                        type="password"
                        value={password}
                        onChange={(e) => { setPassword(e.target.value); setError("") }}
                        placeholder="Password"
                        required
                        autoComplete={mode === "login" ? "current-password" : "new-password"}
                        className="w-full pl-10 pr-4 py-3 bg-slate-800/60 border border-slate-700/50 rounded-lg text-slate-200 placeholder-slate-600 font-mono text-sm focus:outline-none focus:border-slate-500 focus:bg-slate-800/80 focus:shadow-[0_0_15px_rgba(100,116,139,0.1)] transition-all"
                      />
                    </div>

                    {/* Confirm Password (register only) */}
                    {mode === "register" && (
                      <motion.div
                        initial={{ height: 0, opacity: 0 }}
                        animate={{ height: "auto", opacity: 1 }}
                        className="relative group"
                      >
                        <Lock className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500 group-focus-within:text-slate-300 transition-colors" />
                        <input
                          id="auth-confirm-password"
                          type="password"
                          value={confirmPassword}
                          onChange={(e) => { setConfirmPassword(e.target.value); setError("") }}
                          placeholder="Confirm Password"
                          required
                          autoComplete="new-password"
                          className="w-full pl-10 pr-4 py-3 bg-slate-800/60 border border-slate-700/50 rounded-lg text-slate-200 placeholder-slate-600 font-mono text-sm focus:outline-none focus:border-slate-500 focus:bg-slate-800/80 focus:shadow-[0_0_15px_rgba(100,116,139,0.1)] transition-all"
                        />
                      </motion.div>
                    )}

                    {/* Error */}
                    {error && (
                      <motion.p
                        initial={{ opacity: 0, y: -5 }}
                        animate={{ opacity: 1, y: 0 }}
                        className="text-red-400 text-xs font-mono text-center bg-red-500/10 border border-red-500/20 rounded-lg py-2 px-3"
                      >
                        ⚠ {error}
                      </motion.p>
                    )}

                    {/* Success */}
                    {success && (
                      <motion.p
                        initial={{ opacity: 0, y: -5 }}
                        animate={{ opacity: 1, y: 0 }}
                        className="text-green-400 text-xs font-mono text-center bg-green-500/10 border border-green-500/20 rounded-lg py-2 px-3"
                      >
                        ✓ {success}
                      </motion.p>
                    )}

                    {/* Submit */}
                    <Button
                      type="submit"
                      disabled={loading}
                      className="w-full h-12 text-sm font-bold tracking-widest bg-slate-800/80 hover:bg-slate-700 text-slate-200 shadow-[0_0_20px_rgba(255,255,255,0.08)] border border-slate-600/30 rounded-lg transition-all hover:shadow-[0_0_30px_rgba(255,255,255,0.12)] font-orbitron uppercase disabled:opacity-50 disabled:cursor-not-allowed"
                    >
                      {loading ? (
                        <span className="flex items-center gap-2">
                          <span className="w-4 h-4 border-2 border-slate-400 border-t-transparent rounded-full animate-spin" />
                          {mode === "login" ? "Authenticating..." : "Creating..."}
                        </span>
                      ) : (
                        <span className="flex items-center gap-2">
                          {mode === "login" ? "Initialize" : "Create Account"}
                          <ArrowRight className="w-4 h-4" />
                        </span>
                      )}
                    </Button>
                  </form>

                  {/* Toggle */}
                  <div className="mt-6 text-center">
                    <button
                      onClick={() => {
                        setMode(mode === "login" ? "register" : "login")
                        setError("")
                        setSuccess("")
                      }}
                      className="text-xs text-slate-500 hover:text-slate-300 font-mono tracking-wide transition-colors"
                    >
                      {mode === "login"
                        ? "No account? Create identity →"
                        : "Already registered? Sign in →"}
                    </button>
                  </div>

                  {/* Back */}
                  <div className="mt-3 text-center">
                    <button
                      onClick={() => { setMode("landing"); setError(""); setSuccess("") }}
                      className="text-xs text-slate-600 hover:text-slate-400 font-mono transition-colors"
                    >
                      ← back
                    </button>
                  </div>
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </div>
    </main>
  )
}
