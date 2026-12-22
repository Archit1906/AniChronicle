"use client";
import { useState } from "react";
import { Eye, EyeOff } from "lucide-react";
export default function AuthForm({ register }: { register: boolean }) {
  const [visible, setVisible] = useState(false);
  const [pending, setPending] = useState(false);
  return (
    <form
      method="post"
      action={register ? "/auth/register" : "/auth/login"}
      onSubmit={() => setPending(true)}
    >
      <div className="form-row">
        <label htmlFor="email">Email address</label>
        <input
          id="email"
          name="email"
          type="email"
          autoComplete="email"
          maxLength={254}
          required
          placeholder="you@example.com"
        />
      </div>
      <div className="form-row">
        <label htmlFor="password">Password</label>
        <div className="password-field">
          <input
            id="password"
            name="password"
            type={visible ? "text" : "password"}
            autoComplete={register ? "new-password" : "current-password"}
            minLength={register ? 8 : undefined}
            maxLength={256}
            placeholder="Enter password"
            required
          />
          <button
            className="bare"
            type="button"
            title={visible ? "Hide password" : "Show password"}
            aria-label={visible ? "Hide password" : "Show password"}
            onClick={() => setVisible((value) => !value)}
          >
            {visible ? <EyeOff size={19} /> : <Eye size={19} />}
          </button>
        </div>
      </div>
      <button className="btn primary" type="submit" disabled={pending}>
        {pending ? "Please wait…" : register ? "Create account" : "Sign in"}
      </button>
    </form>
  );
}
