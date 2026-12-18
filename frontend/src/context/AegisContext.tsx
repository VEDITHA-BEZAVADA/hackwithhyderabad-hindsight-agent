"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, HealthResponse } from "@/lib/api";

interface AegisContextValue {
  health: HealthResponse | null;
  loadingHealth: boolean;
  backendError: string | null;
  simulateOutage: boolean;
  setSimulateOutage: (val: boolean) => void;
  refreshHealth: (force?: boolean) => Promise<void>;
  setTotalMemories: (count: number) => void;
}

const AegisContext = createContext<AegisContextValue | undefined>(undefined);

export function AegisProvider({ children }: { children: React.ReactNode }) {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [loadingHealth, setLoadingHealth] = useState<boolean>(true);
  const [backendError, setBackendError] = useState<string | null>(null);
  const [simulateOutage, setSimulateOutage] = useState<boolean>(false);

  const refreshHealth = useCallback(async (force = false) => {
    try {
      const data = await api.getHealth(force);
      setHealth(data);
      setBackendError(null);
    } catch (err) {
      setBackendError(
        err instanceof Error ? err.message : "Backend API unreachable"
      );
    } finally {
      setLoadingHealth(false);
    }
  }, []);

  const setTotalMemories = useCallback((count: number) => {
    setHealth((prev) =>
      prev
        ? {
            ...prev,
            hindsight: {
              ...prev.hindsight,
              total_memories: count,
            },
          }
        : prev
    );
  }, []);

  useEffect(() => {
    refreshHealth(false);
    const interval = setInterval(() => {
      refreshHealth(false);
    }, 15000);
    return () => clearInterval(interval);
  }, [refreshHealth]);

  return (
    <AegisContext.Provider
      value={{
        health,
        loadingHealth,
        backendError,
        simulateOutage,
        setSimulateOutage,
        refreshHealth,
        setTotalMemories,
      }}
    >
      {children}
    </AegisContext.Provider>
  );
}

export function useAegis() {
  const ctx = useContext(AegisContext);
  if (!ctx) {
    throw new Error("useAegis must be used within AegisProvider");
  }
  return ctx;
}
