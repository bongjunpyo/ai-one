import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { Modal } from "./Modal";

function setup() {
  const onClose = vi.fn();
  render(
    <Modal open onClose={onClose} title="일정 추가" footer={<button type="button">저장</button>}>
      <input aria-label="이름" />
    </Modal>,
  );
  return { onClose, user: userEvent.setup() };
}

test("열리면 첫 입력칸에 포커스 · 제목으로 이름 붙음", () => {
  setup();
  expect(screen.getByRole("dialog", { name: "일정 추가" })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "닫기" })).toHaveFocus();
});

test("Esc로 닫힘", async () => {
  const { onClose, user } = setup();
  await user.keyboard("{Escape}");
  expect(onClose).toHaveBeenCalledTimes(1);
});

test("Tab이 모달 안에서 돈다 (마지막 → 처음)", async () => {
  const { user } = setup();
  screen.getByRole("button", { name: "저장" }).focus();
  await user.tab();
  expect(screen.getByRole("button", { name: "닫기" })).toHaveFocus();
  await user.tab({ shift: true });
  expect(screen.getByRole("button", { name: "저장" })).toHaveFocus();
});

test("닫히면 열기 전 포커스로 돌아간다", () => {
  const opener = document.createElement("button");
  document.body.appendChild(opener);
  opener.focus();
  const { rerender } = render(
    <Modal open onClose={() => {}} title="t">
      <p>내용</p>
    </Modal>,
  );
  rerender(
    <Modal open={false} onClose={() => {}} title="t">
      <p>내용</p>
    </Modal>,
  );
  expect(opener).toHaveFocus();
});
