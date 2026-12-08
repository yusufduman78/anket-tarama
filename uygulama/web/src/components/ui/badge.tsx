import { cva, type VariantProps } from "class-variance-authority";
import type * as React from "react";
import { cn } from "../../lib/utils";

/**
 * Durum etiketleri. `basari`, `uyari`, `hata` ve `bilgi` gerekçe ve önem
 * derecesini ayırmak için kullanılır (#103, 2. adım).
 */
const badgeVariants = cva(
  "inline-flex w-fit shrink-0 items-center gap-1 whitespace-nowrap rounded-full border px-2 py-0.5 text-xs font-medium [&>svg]:pointer-events-none [&>svg]:size-3",
  {
    variants: {
      variant: {
        default: "border-transparent bg-primary text-primary-foreground",
        secondary: "border-transparent bg-secondary text-secondary-foreground",
        outline: "border-border text-foreground",
        basari: "border-basari/30 bg-basari/10 text-basari",
        uyari: "border-uyari/30 bg-uyari/10 text-uyari",
        hata: "border-destructive/30 bg-destructive/10 text-destructive",
        bilgi: "border-bilgi/30 bg-bilgi/10 text-bilgi",
      },
    },
    defaultVariants: { variant: "default" },
  },
);

function Badge({
  className,
  variant,
  ...props
}: React.ComponentProps<"span"> & VariantProps<typeof badgeVariants>) {
  return <span data-slot="badge" className={cn(badgeVariants({ variant }), className)} {...props} />;
}

export { Badge, badgeVariants };
