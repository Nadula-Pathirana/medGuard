import type { ChatResponse, Health } from "./types";

const API_URL = (import.meta.env.VITE_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

export class ApiError extends Error {
    status: number;
    constructor(status: number, message: string) {
        super(message);
        this.name = "ApiError";
        this.status = status;
    }
}

export async function sendChat(sessionId: string, message: string, signal?: AbortSignal): Promise<ChatResponse> {
    const res = await fetch(`${API_URL}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: sessionId, message }),
        signal,
    });
    if (!res.ok) {
        let detail = "";
        try {
            const body = await res.json();
            if (typeof body?.detail === "string") detail = body.detail; // FastAPI validation errors are arrays: ignore those
        } catch {
            /* non-JSON error body */
        }
        throw new ApiError(res.status, detail || `Request failed (${res.status})`);
    }
    return (await res.json()) as ChatResponse;
}

export async function getHealth(): Promise<Health> {
    const res = await fetch(`${API_URL}/health`);
    if (!res.ok) throw new ApiError(res.status, "Health check failed");
    return (await res.json()) as Health;
}

export function describeError(e: unknown): string {
    if (e instanceof ApiError) {
        return e.status >= 500 ? "The AI service had a problem. Please try again in a moment." : e.message;
    }
    if (e instanceof TypeError) {
        return "Can't reach the server. Check that the backend is running and the API URL is correct.";
    }
    return "Something went wrong. Please try again.";
}