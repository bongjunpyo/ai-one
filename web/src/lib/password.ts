// 비밀번호 규칙 (명세 POST /auth/signup · 계획 C30). 서버가 정본이고 화면·목은 같은 규칙으로 미리 검사한다.
export const PW_SYMBOLS = "!@#$%^&*";

/** 8~64자 · 쓸 수 있는 문자는 영문·숫자·!@#$%^&*뿐 · 셋 다 1개 이상 */
export const isStrongPassword = (pw: string) =>
  /^[A-Za-z0-9!@#$%^&*]{8,64}$/.test(pw) && /[A-Za-z]/.test(pw) && /\d/.test(pw) && /[!@#$%^&*]/.test(pw);

export const PW_RULE = `8~64자, 영문 · 숫자 · 특수문자(${PW_SYMBOLS})를 하나씩 넣어 주세요. 공백 · 한글 · 다른 기호는 쓸 수 없어요.`;
