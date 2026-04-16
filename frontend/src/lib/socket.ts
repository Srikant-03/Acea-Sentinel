"use client"

import { io } from "socket.io-client"

// Socket instance — does NOT auto-connect on import.
// Call socket.connect() when the war room mounts, and
// socket.disconnect() when it unmounts.
export const socket = io(process.env.NEXT_PUBLIC_BACKEND_URL || "http://localhost:8000", {
    transports: ["websocket"],
    autoConnect: false,
    withCredentials: true,
})
