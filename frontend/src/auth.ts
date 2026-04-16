import NextAuth from "next-auth"
import Credentials from "next-auth/providers/credentials"
import type { User } from "next-auth"

const backendUrl =
  process.env.BACKEND_URL ||
  process.env.NEXT_PUBLIC_BACKEND_URL ||
  "http://localhost:8000"

export const { handlers, auth, signIn, signOut } = NextAuth({
  trustHost: true,
  pages: {
    signIn: "/",
  },
  session: {
    strategy: "jwt",
  },
  providers: [
    Credentials({
      name: "Credentials",
      credentials: {
        username: { label: "Username", type: "text" },
        password: { label: "Password", type: "password" },
      },
      async authorize(credentials) {
        if (!credentials?.username || !credentials?.password) {
          return null
        }

        const res = await fetch(`${backendUrl}/api/auth/token`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            username: credentials.username,
            password: credentials.password,
          }),
          cache: "no-store",
        })

        if (!res.ok) {
          return null
        }

        const data = await res.json()
        const user = data?.user
        if (!user?.username) {
          return null
        }

        const authenticatedUser: User = {
          id: String(user.id ?? user.username),
          name: user.username,
        }

        ;(authenticatedUser as User & { username?: string; role?: string }).username = user.username
        ;(authenticatedUser as User & { username?: string; role?: string }).role = user.role ?? "user"

        return authenticatedUser
      },
    }),
  ],
  callbacks: {
    async jwt({ token, user }) {
      if (user) {
        const authUser = user as User & { role?: string; username?: string }
        token.role = authUser.role ?? "user"
        token.username = authUser.username ?? authUser.name
        token.user_id = authUser.id
      }
      return token
    },
    async session({ session, token }) {
      if (session.user) {
        const sessionUser = session.user as User & {
          id?: string
          role?: string
          username?: string | null
        }

        sessionUser.id = typeof token.user_id === "string" ? token.user_id : token.sub
        sessionUser.role = typeof token.role === "string" ? token.role : undefined
        sessionUser.username = typeof token.username === "string" ? token.username : session.user.name
      }
      return session
    },
    authorized({ auth, request }) {
      if (request.nextUrl.pathname.startsWith("/war-room")) {
        return !!auth
      }
      return true
    },
  },
})
