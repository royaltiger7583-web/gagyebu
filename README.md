# 내 가계부

혼자 쓰는 가계부 웹앱이에요. 휴대폰 홈 화면에 앱처럼 설치해서 쓰고, 인터넷이 없어도 열려요.

- 내역은 앱을 쓰는 기기의 브라우저에만 저장돼요. 이 저장소나 서버로 보내지 않아요.
- 기기를 바꾸기 전에 앱의 **관리 → 백업 파일 저장**으로 백업하세요. 백업 파일은 이 저장소에 올리지 마세요.

## 시험

실제로 쓰는 상황 25가지를 휴대폰처럼 따라 해 보는 시험이 `tests/e2e.py`에 있어요. 앱을 고친 뒤에는 이 시험이 모두 통과하는지 확인하고 올려요.

```
pip install playwright && playwright install chromium
python3 tests/e2e.py
```

글꼴은 [Pretendard](https://github.com/orioncactus/pretendard)이고, SIL Open Font License를 따라요(`font-LICENSE.txt`).
