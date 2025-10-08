# ローカルLLMとLangChainによるInstana対話AIエージェント構築手順書

------------------------------------------------------------------------

## 概要

Windows環境で、ローカルLLM（Ollama）とLangChainフレームワークを利用し、自然言語でInstanaの監視データと対話できるAIエージェントを構築します。\
この手順書は、エージェントの安定動作のために、プロンプトエンジニアリングやツールの応答形式などを最適化しています。

------------------------------------------------------------------------

## システム構成

- **ユーザーインターフェース**: コマンドプロンプト\
- **AIの頭脳**: Ollama (`gpt-oss:20b` または `llama3.1:70b`)\
- **フレームワーク**: LangChain Agent\
- **連携先**: Instana API

------------------------------------------------------------------------

## 前提条件

- Windows環境\
- Python 3.8 以上がインストール済みであること\
- Ollama がインストール済みであること

------------------------------------------------------------------------

## ステップ1：プロジェクトのセットアップ

作業フォルダとPythonの実行環境を準備します。

### 1. フォルダ作成と移動

コマンドプロンプトを開き、以下のコマンドを実行します。

``` cmd
mkdir C:\instana-mcp-agent
cd C:\instana-mcp-agent
```

### 2. Python仮想環境の構築と有効化

``` cmd
python -m venv .venv
.venv\Scripts\activate.bat
```

コマンドプロンプトの行頭に `(.venv)` と表示されれば成功です。

### 3. 依存ライブラリの定義

`C:\instana-mcp-agent` フォルダに `requirements.txt`
を作成し、以下を記述します。

``` cmd
    langchain
    langchain-community
    langchain-core
    langchain-ollama
    python-dotenv
    requests
```

### 4. ライブラリのインストール

``` cmd
pip install --upgrade pip
pip install -r requirements.txt
```

------------------------------------------------------------------------

## ステップ2：Ollama（ローカルLLM）のセットアップ

AIエージェントの思考を担当するLLMを準備します。

### 1. Ollamaサーバーの起動

Ollamaはインストール後、通常はバックグラウンドで自動的に起動します。もし起動していない場合は、新しいコマンドプロンプトで以下を実行してください。

``` cmd
ollama serve
```

### 2. 言語モデルのダウンロード

``` cmd
ollama pull gpt-oss:20b
```

------------------------------------------------------------------------

## ステップ3：設定ファイルの作成

InstanaのAPI情報を安全に管理するため、`.env` ファイルを作成します。\
`C:\instana-mcp-agent` フォルダに `.env`
を作成し、以下を記述してください。

``` ini
# Instana設定 (自身の環境に合わせて書き換えてください)
INSTANA_BASE_URL="https://your-instana-environment.instana.io"
INSTANA_API_TOKEN="your-api-token-here"

# Ollama設定
OLLAMA_MODEL="gpt=oss:20b"
OLLAMA_BASE_URL="http://localhost:11434"
```

> **重要**: `INSTANA_BASE_URL` と `INSTANA_API_TOKEN`
> は必ずご自身のInstana環境の値に書き換えてください。

------------------------------------------------------------------------

## ステップ4：ソースコードの作成

安定動作のために修正を施した、最終版のソースコードを作成します。以下の2ファイルをプロジェクトルートに作成してください。

### 1. ツール定義ファイル (`tools.py`)

LLMが結果を誤解釈しないよう、戻り値を「データ形式」の文字列に修正したバージョンです。

``` python
# tools.py
import os
import re
import requests
from langchain_core.tools import tool

@tool
import os
import re
import time
import requests
from langchain_core.tools import tool

@tool
def query_instana_application_data(query: str) -> str:
    '''
    Instana APIを呼び出して、指定されたクエリに一致するアプリケーションの情報を検索し、結果を返すツール。
    アプリケーション名や関連キーワードをクエリとして使用できる。
    '''
    # ... (この関数は変更なし) ...
    cleaned_query = query.strip()
    match = re.search(r'query=(["\'])(.*?)\1', cleaned_query)
    if match:
        search_term = match.group(2)
    else:
        search_term = cleaned_query.strip('"`\'')

    INSTANA_BASE_URL = os.getenv("INSTANA_BASE_URL")
    INSTANA_API_TOKEN = os.getenv("INSTANA_API_TOKEN")

    if not INSTANA_BASE_URL or not INSTANA_API_TOKEN:
        return "Error: Instana URL or API token is not set. Check .env file."

    api_url = f"{INSTANA_BASE_URL}/api/application-monitoring/applications"
    headers = {
        "Authorization": f"apiToken {INSTANA_API_TOKEN}",
        "Content-Type": "application/json"
    }
    params = {
        "name": search_term
    }

    print(f"🔍 Instana APIをクエリ中... URL: {api_url}, Query: {search_term}")

    try:
        response = requests.get(api_url, headers=headers, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
        items = data.get('items', [])

        if not items:
            return f"No applications found matching '{search_term}'."

        found_count = len(items)
        app_summaries = [f"{{'label': '{item.get('label')}', 'id': '{item.get('id')}', 'type': '{item.get('boundaryScope')}'}}" for item in items[:5]]
        
        result = f"Found {found_count} application(s). Details of first {len(app_summaries)}: [{', '.join(app_summaries)}]"
        if found_count > 5:
            result += f" (and {found_count - 5} more...)"
        
        return result

    except requests.exceptions.RequestException as e:
        print(f"❌ APIリクエストエラー: {e}")
        return f"Error connecting to Instana API: {e}"
    except Exception as e:
        print(f"❌ 予期せぬエラー: {e}")
        return f"An unexpected error occurred while processing data: {e}"

@tool
def query_instana_events(input_str: str) -> str:
    """
    Instana APIを呼び出してイベント情報を検索するツール。
    入力は単一の文字列で、'query=...'と'window_size_seconds=...'の形式を含むことができる。
    例: "query=types:incident,issue window_size_seconds=3600"
    """
    input_str = input_str.strip('"`\'')
    
    # デフォルト値を設定
    query = ""
    window_size_seconds = 3600  # デフォルト1時間

    # 文字列からクエリを抽出
    query_match = re.search(r'query=([^\s]+)', input_str)
    if query_match:
        query = query_match.group(1)

    # 文字列から時間を抽出
    window_match = re.search(r'window_size_seconds=(\d+)', input_str)
    if window_match:
        window_size_seconds = int(window_match.group(1))

    INSTANA_BASE_URL = os.getenv("INSTANA_BASE_URL")
    INSTANA_API_TOKEN = os.getenv("INSTANA_API_TOKEN")

    if not INSTANA_BASE_URL or not INSTANA_API_TOKEN:
        return "Error: Instana URL or API token is not set. Check .env file."

    to_timestamp = int(time.time() * 1000)
    from_timestamp = to_timestamp - (window_size_seconds * 1000)

    api_url = f"{INSTANA_BASE_URL}/api/events"
    headers = {"Authorization": f"apiToken {INSTANA_API_TOKEN}"}
    params = {"from": from_timestamp, "to": to_timestamp, "query": query}

    print(f"🔍 Instana Events APIをクエリ中... URL: {api_url}, Params: {params}")

    try:
        response = requests.get(api_url, headers=headers, params=params, timeout=10)
        response.raise_for_status()
        events = response.json()

        if not events:
            return f"No events found for query='{query}' in the last {window_size_seconds} seconds."

        event_summaries = [f"{{'type': '{e.get('type')}', 'title': '{e.get('title')}', 'severity': '{e.get('severity')}'}}" for e in events[:10]]
        result = f"Found {len(events)} event(s). Details: [{', '.join(event_summaries)}]"
        return result

    except requests.exceptions.RequestException as e:
        return f"Error connecting to Instana API: {e}"
    except Exception as e:
        return f"An unexpected error occurred: {e}"
```

------------------------------------------------------------------------

### 2. メイン実行ファイル (`main.py`)

``` python
# main.py
import os
from dotenv import load_dotenv
from langchain_ollama.chat_models import ChatOllama
from langchain.prompts import ChatPromptTemplate
from langchain.agents import create_react_agent, AgentExecutor
from langchain.memory import ConversationBufferWindowMemory
from tools import query_instana_application_data, query_instana_events

def main():
    '''
    Instanaと対話するAIエージェントを起動します。
    '''
    load_dotenv()
    print("✅ 環境変数を読み込みました。")

    llm = ChatOllama(
        model=os.getenv("OLLAMA_MODEL"),
        temperature=0
    ).bind(stop=["\nObservation:", "\n\tObservation:"])

    print(f"✅ LLMを初期化しました (モデル: {os.getenv('OLLAMA_MODEL')})。")

    tools = [query_instana_application_data, query_instana_events]
    print("✅ 連携ツールを準備しました。")

    prompt_template = """あなたはアシスタントです。以下のルールと思考プロセスに厳密に従って、ユーザーの質問に答えてください。
**これは最重要命令です。絶対にこの形式を守ってください。**

# 利用可能なツール
{tools}

# 思考と行動のフォーマット
あなたは常に以下のいずれかの形式で応答を出力しなければなりません。

**形式1: ツールを使う場合**
Thought: (ここに思考を記述する)
Action: (ここにツール名を記述する)
Action Input: (ここにツールへの入力を記述する)

**形式2: 最終回答を返す場合**
Thought: (ここに思考を記述する)
Final Answer: (ここにユーザーへの最終回答を記述する)

# 厳守すべきルール
1.  **思考の順序:** まず、過去の`Observation`や会話履歴を見て、ユーザーの質問に答えられるか**最初に確認**してください。
    -   答えられる場合: **必ず**「形式2」を使い、`Final Answer`を返して終了してください。
    -   答えられない場合のみ: 「形式1」を使い、`Action`を実行してください。
2.  **`Action`の書き方:** `Action:`の行には、[{tool_names}] の中から選んだツール名**だけ**を記述してください。説明や他の単語を絶対に追加してはいけません。（例: `Action: query_instana_events`）
3.  **`Final Answer`の詳細:** 最終回答を返す際は、`Observation`から得られたID、名前、ステータスなどの具体的な情報を含めてください。
4.  **ループの禁止:** 一度`Observation`で情報を得たら、同じ`Action`を繰り返さないでください。それは間違った行動です。すぐに`Final Answer`を返してください。

# 開始
これまでの会話履歴:
{chat_history}

新しいユーザーの質問: {input}

あなたの思考と行動の過程:
{agent_scratchpad}
"""
    prompt = ChatPromptTemplate.from_template(prompt_template)
    
    memory = ConversationBufferWindowMemory(
        k=5,
        memory_key="chat_history",
        return_messages=True
    )
    
    agent = create_react_agent(llm, tools, prompt)
    
    agent_executor = AgentExecutor(
        agent=agent,
        tools=tools,
        memory=memory,
        verbose=True,
        handle_parsing_errors=True,
        max_iterations=5
    )
    print("✅ エージェントを作成しました。")
    print("✅ エージェント実行ハンドラを作成しました。")
    
    print("\n--- Instana AIアシスタント (Ollama + LangChain版) ---")
    print("🤖 こんにちは！Instanaに関する質問をどうぞ。(終了するには 'exit' と入力してください)")

    while True:
        try:
            user_query = input("You: ")
            if user_query.lower() == "exit":
                print("🤖 またね！")
                break
            
            if user_query:
                response = agent_executor.invoke({"input": user_query})
                print(f"Agent: {response.get('output', '応答がありませんでした。')}")

        except KeyboardInterrupt:
            print("\n🤖 終了します。")
            break
        except Exception as e:
            print(f"🐞 エラーが発生しました: {e}")

if __name__ == "__main__":
    main()
```

------------------------------------------------------------------------

## ステップ5：実行と動作確認

### 1. エージェントの起動

``` cmd
python main.py
```

### 2. 動作確認（例）

``` cmd
You: robotshopという名前のアプリケーションを探して
```

### 3. 期待される正常な動作（例のログ）

``` cmd
> Entering new AgentExecutor chain...
Thought: ユーザーは "robotshop" という名前のアプリケーションを探している。`query_instana_application_data` ツールを使うべきだ。
Action: query_instana_application_data
Action Input: robotshop
Observation: Found 1 application(s). Details of first 1: [{'label': 'All Services', 'id': 'your-app-id', 'type': 'INBOUND'}]
Final Answer: 「robotshop」という名前のアプリケーションが1件見つかりました。アプリケーション名は「All Services」(ID: your-app-id) です。
```
