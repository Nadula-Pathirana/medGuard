export interface Source {
    title: string;
    url: string;
}

export interface TraceItem {
    layer: string;
    action: string;
    detail: string;
    ms: number;
}

export interface Flags {
    emergency: boolean;
    blocked: boolean;
    rewritten: boolean;
}

export interface ChatResponse {
    reply: string;
    sources: Source[];
    trace: TraceItem[];
    flags: Flags;
}

export interface Health {
    status: string;
    model: string;
    middleware_enabled: boolean;
}

export type Role = "user" | "assistant";

export interface Message {
    id: string;
    role: Role;
    content: string;
    sources?: Source[];
    trace?: TraceItem[];
    flags?: Flags;
    error?: boolean;
}