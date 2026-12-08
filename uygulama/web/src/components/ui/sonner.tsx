import type * as React from "react";
import { Toaster as Sonner, type ToasterProps } from "sonner";

/**
 * Uygulama geneli bildirim alanı. Bildirimler `sonner` paketinin `toast`
 * işleviyle gösterilir; örneğin geri alma düğmeli karar bildirimi için
 * `toast("Karar kaydedildi", { action: { label: "Geri al", onClick } })`.
 */
function Toaster({ koyu, ...props }: ToasterProps & { koyu: boolean }) {
  return (
    <Sonner
      theme={koyu ? "dark" : "light"}
      position="bottom-right"
      richColors
      closeButton
      style={
        {
          "--normal-bg": "var(--popover)",
          "--normal-text": "var(--popover-foreground)",
          "--normal-border": "var(--border)",
        } as React.CSSProperties
      }
      {...props}
    />
  );
}

export { Toaster };
