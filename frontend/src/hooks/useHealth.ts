import { useEffect, useState } from "react";
import { getHealth } from "../api";
import type { Health } from "../types";

export function useHealth(): Health | "offline" | null {
    const [health, setHealth] = useState<Health | "offline" | null>(null);
    useEffect(() => {
        let alive = true;
        getHealth()
            .then((h) => alive && setHealth(h))
            .catch(() => alive && setHealth("offline"));
        return () => {
            alive = false;
        };
    }, []);
    return health;
}