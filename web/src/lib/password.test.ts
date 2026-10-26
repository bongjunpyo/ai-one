import { describe, expect, test } from "vitest";
import { isStrongPassword } from "./password";

// 계획서 BE-03 is_strong_password 예시와 같은 표 (C30). 서버 테스트와 결과가 같아야 한다.
describe("isStrongPassword (C30)", () => {
  test.each([
    ["abcdef1!", true],
    ["Aa1!Aa1!" + "x".repeat(56), true], // 64자
    ["abcdefg1", false], // 기호 없음
    ["abcdefg!", false], // 숫자 없음
    ["1234567!", false], // 영문 없음
    ["abcdef1-", false], // 허용 기호 없음
    ["abcd1!-x", false], // 허용 밖 기호
    ["abcd1! x", false], // 공백
    ["ab1!", false], // 8자 미만
    ["1234567a!".repeat(8), false], // 72자
    ["한글비밀번호1!", false],
  ])("%s → %s", (pw, ok) => expect(isStrongPassword(pw)).toBe(ok));
});
