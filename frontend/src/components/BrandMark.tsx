import { cn } from "../lib/utils";

export function BrandMark({ className }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 28 28"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={cn("h-6 w-6", className)}
      aria-hidden="true"
    >
      <rect
        x="1"
        y="1"
        width="26"
        height="26"
        rx="7"
        fill="#111113"
        stroke="rgba(255,255,255,0.16)"
      />
      <path
        d="M8.5 18.5V9.5H14.2C16.2 9.5 17.5 10.6 17.5 12.35C17.5 13.85 16.5 14.95 14.9 15.15L18.2 18.5H15.4L12.5 15.35H10.7V18.5H8.5ZM10.7 13.55H13.85C14.75 13.55 15.3 13.1 15.3 12.4C15.3 11.7 14.75 11.25 13.85 11.25H10.7V13.55Z"
        fill="#FAFAFA"
      />
      <circle cx="20.5" cy="8.5" r="2.2" fill="#10B981" />
    </svg>
  );
}
