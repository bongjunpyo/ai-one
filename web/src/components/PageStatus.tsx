import { Button } from "./ui/Button";

export function PageStatus({ kind, onRetry }: { kind: "loading" | "error"; onRetry?: () => void }) {
  if (kind === "loading")
    return (
      <div role="status" className="grid place-items-center py-24 text-sm text-muted">
        불러오는 중이에요
      </div>
    );
  return (
    <div role="alert" className="mx-auto flex max-w-md flex-col items-center gap-4 py-24 text-center">
      <p className="text-base text-ink">서버에 연결할 수 없어요. 잠시 후 다시 시도해 주세요.</p>
      {onRetry && (
        <Button variant="secondary" onClick={onRetry}>
          다시 시도
        </Button>
      )}
    </div>
  );
}
