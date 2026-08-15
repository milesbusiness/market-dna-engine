"use client";

import { useEffect } from "react";
import { installGlobalErrorLogging } from "@/lib/logger";

export default function ErrorLoggerInit() {
  useEffect(() => {
    installGlobalErrorLogging();
  }, []);
  return null;
}
