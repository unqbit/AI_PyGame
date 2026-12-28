# Explain It to Me

파이썬으로 만들고, 메모리를 배우는 게임

<p align="center">
  <a href="https://explain.unqbit.com/"><img src="docs/images/button-play.svg" width="220" alt="게임 하기"></a>
  <a href="docs/MAKE.md"><img src="docs/images/button-make.svg" width="220" alt="게임 직접 만들어보기"></a>
</p>

## 게임 진행 순서

<img src="docs/images/make-flow.svg" alt="게임 진행 순서. 1 대화로 설명, 2 AI가 로직 작성, 3 한 단계씩 실행, 4 기대값과 같으면 클리어. 다르면 AI에게 다시 말해 로직을 고친다.">

AI에게 할 일을 말로 설명하면 AI가 로직을 적고, 실행한 칸이 기대값과 같으면 클리어다.

## 게임 구조

<img src="docs/images/make-structure.svg" alt="게임 구조. 맨 위 점선 상자는 웹 화면 연결인 web.py이다. 그 아래 게임 진행 층에 play.py(판정, 클리어, 다시 하기)와 chat.py(대화 진행)가, 게임 기능 층에 ai_*.py(ai_prompt, ai_chat, ai_formats)와 manual.py(AI 대화, 설명서), rules.py(판정, 제한), debugger.py(재생), memories.py(메모리 불러오기)가, 그 아래 실행 층에 mcu.py(파이썬 줄로 실행)가, 맨 아래 층에 memlang의 점선 상자 commands.json(명령 이름과 뜻), language.py(명령 목록 읽기), parse.py(읽기, 검사)와 lang.py(ko.json의 글 꺼내기)가 있다. 화살표는 위층에서 아래층으로 간다. 점선 상자 memories/*.json(문제 파일)은 memories.py가 읽는다.">

웹 화면은 `web.py`로 파이썬 코드와 이어진다. 위층만 아래층을 쓴다. 칩에 빗대면 웹은 IDE, `memlang`은 어셈블리어, `mcu.py`는 MCU다([메모리 게임 구조](docs/PRACTICE.md#파일)).

## 게임 하기

PC나 폰의 브라우저로 **https://explain.unqbit.com/** 을 연다. 내 AI 키를 넣는 법과 조작법은 [게임하기](docs/PLAY.md)에 있다.

## 게임 직접 만들어보기

완성된 웹 화면을 내 컴퓨터에서 켜고, 메모리 화면에 보일 것을 파이썬으로 단계마다 만든다. 파이썬 3.12만 있으면 되고 AI 키는 없어도 된다([게임 직접 만들어보기](docs/MAKE.md)).

## 더 볼 문서

[게임 설계](docs/GAME_DESIGN.md) · [메모리 게임 구조](docs/PRACTICE.md) · [내 PC에서 따라 하기](docs/SETUP.md) · [아키텍처](docs/ARCHITECTURE.md) · [웹](docs/WEB.md) · [현재 상태](docs/STATUS.md) · [로그인과 기록](docs/ONLINE.md) · [아직 정하지 않은 것](QUESTIONS.md)
