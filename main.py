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