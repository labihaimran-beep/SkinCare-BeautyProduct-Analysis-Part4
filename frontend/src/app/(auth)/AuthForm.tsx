"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Button, Card, ErrorBox, Field, Input } from "@/components/ui";
import { useAuth } from "@/lib/auth";

export default function AuthForm({ mode }: { mode: "login" | "register" }) {
  const { user, login, register } = useAuth();
  const router = useRouter();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const isLogin = mode === "login";

  useEffect(() => { if (user) router.replace("/dashboard"); }, [user, router]);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true); setError(null);
    try {
      if (isLogin) await login(email, password); else await register(email, name, password);
      router.replace("/dashboard");
    } catch (err: any) { setError(err.message); } finally { setBusy(false); }
  }

  return (
    <main className="flex min-h-screen items-center justify-center p-4">
      <Card className="w-full max-w-md p-8">
        <div className="mb-6 text-center">
          <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-xl bg-brand-600 text-xl text-white">▶</div>
          <h1 className="text-xl font-semibold text-slate-900">{isLogin ? "Welcome back" : "Create your account"}</h1>
          <p className="mt-1 text-sm text-slate-500">Schedule product videos and publish them to YouTube automatically.</p>
        </div>
        <form onSubmit={submit} className="space-y-4">
          {!isLogin && <Field label="Name"><Input required maxLength={80} value={name} onChange={(e) => setName(e.target.value)} /></Field>}
          <Field label="Email"><Input type="email" required autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
          <Field label="Password" hint={isLogin ? undefined : "At least 8 characters"}>
            <Input type="password" required minLength={isLogin ? 1 : 8} autoComplete={isLogin ? "current-password" : "new-password"} value={password} onChange={(e) => setPassword(e.target.value)} />
          </Field>
          <ErrorBox message={error} />
          <Button type="submit" disabled={busy} className="w-full">{busy ? "Please wait…" : isLogin ? "Log in" : "Sign up"}</Button>
        </form>
        <p className="mt-4 text-center text-sm text-slate-500">
          {isLogin ? "New here? " : "Already registered? "}
          <Link href={isLogin ? "/register" : "/login"} className="font-medium text-brand-600 hover:underline">{isLogin ? "Create an account" : "Log in"}</Link>
        </p>
      </Card>
    </main>
  );
}
