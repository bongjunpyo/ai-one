import { render, screen } from "@testing-library/react";
import { Placeholder } from "./Placeholder";

test("빈 셸에 서비스 이름이 보인다", () => {
  render(<Placeholder />);
  expect(screen.getByText("AI:ON")).toBeInTheDocument();
});
