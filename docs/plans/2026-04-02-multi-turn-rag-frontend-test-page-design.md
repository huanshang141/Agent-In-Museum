# Multi-Turn RAG Frontend Test Page Design

**Date:** 2026-04-02
**Goal:** Create a frontend test page for multi-turn RAG functionality with both interactive chat mode and single query analysis mode, visualizing the full internal node trace.

---

## 1. Architecture & Component Structure

```
frontend/src/
├── pages/
│   └── MultiTurnRagTestPage.vue        # Main page with mode switcher
├── components/
│   └── multi-turn-rag/
│       ├── SessionSelector.vue          # Select/create test sessions
│       ├── ChatInterface.vue            # Interactive chat mode UI
│       ├── SingleQueryPanel.vue         # Single query analysis mode
│       ├── TraceTimeline.vue            # Vertical flow container for trace
│       ├── AttemptGroup.vue             # Groups nodes by attempt number
│       ├── NodeTraceCard.vue            # Individual node card (rewrite/retrieve/grade/etc)
│       └── TransformBadge.vue           # Shows transform type between attempts
├── services/
│   └── multiTurnRagApi.js               # API calls for multi-turn chat
└── config/
    └── multiTurnRagConfig.js            # Test templates, default settings
```

The page follows `RagLabPage.vue` pattern:
- Tabs for mode switching (Interactive Chat / Single Query Analysis)
- Left column: Input/Chat controls
- Right column: Trace visualization
- Bottom sections: Results and history

---

## 2. Data Flow & API Integration

**API Endpoint:** `POST /api/v1/multi-turn-chat/ask`

**Request:**
```json
{
  "session_id": "uuid",
  "message": "故宫是什么时候建的?",
  "max_attempts": 2,
  "rerank_provider": "auto",
  "rerank_model": null,
  "rerank_top_n": null
}
```

**Response:**
```json
{
  "session_id": "uuid",
  "answer": "故宫始建于明永乐四年(1406年)...",
  "attempts_used": 2,
  "final_relevance_score": 0.78,
  "trace": [
    {
      "attempt": 1,
      "query": "故宫是什么时候建的?",
      "transform_type": null,
      "retrieved_count": 5,
      "relevance_score": 0.42,
      "is_relevant": false,
      "grade_reason": "文档主要介绍位置信息，缺少建造时间"
    },
    {
      "attempt": 2,
      "query": "故宫建造历史年代",
      "transform_type": "stepback",
      "retrieved_count": 5,
      "relevance_score": 0.78,
      "is_relevant": true,
      "grade_reason": "文档详细介绍了建造年代"
    }
  ]
}
```

**Data Flow:**
1. User selects/creates session → `SessionSelector.vue`
2. User sends message → `ChatInterface.vue` or `SingleQueryPanel.vue`
3. API call → `multiTurnRagApi.js`
4. Response parsed → Trace data extracted
5. `TraceTimeline.vue` renders node transitions based on trace

**Session Management:**
- Fetch existing sessions via existing `/chat/sessions` endpoint
- Create test session via existing `/chat/sessions` endpoint with test exhibit
- Store current `session_id` in page state

---

## 3. Trace Visualization Design

**Compact Vertical Trace Flow:**

```
┌─────────────────────────────────────────┐
│  Retrieval Trace                         │
├─────────────────────────────────────────┤
│                                          │
│  ▼ Attempt 1                             │
│  ┌─────────────────────────────────────┐│
│  │ 📝 REWRITE                          ││
│  │    "故宫是什么时候建的?"              ││
│  ├─────────────────────────────────────┤│
│  │ 🔍 RETRIEVE · 5 docs                ││
│  ├─────────────────────────────────────┤│
│  │ ⚖️ GRADE · ❌ 0.42                  ││
│  │    文档缺少建造时间信息               ││
│  └─────────────────────────────────────┘│
│           ↓                              │
│  🔄 TRANSFORM: stepback                  │
│    "故宫建造历史年代"                     │
│           ↓                              │
│  ▼ Attempt 2                             │
│  ┌─────────────────────────────────────┐│
│  │ 🔍 RETRIEVE · 5 docs                ││
│  ├─────────────────────────────────────┤│
│  │ ⚖️ GRADE · ✅ 0.78                  ││
│  │    文档详细介绍了建造年代             ││
│  └─────────────────────────────────────┘│
│           ↓                              │
│  ✨ GENERATE                             │
│    故宫始建于明永乐四年...                │
│                                          │
└─────────────────────────────────────────┘
```

**Compact Node Cards:**

| Node | Icon | Display (one line each) |
|------|------|-------------------------|
| REWRITE | 📝 | Query text (truncated) |
| RETRIEVE | 🔍 | Doc count |
| GRADE | ⚖️ | Score + status icon + reason (expandable) |
| TRANSFORM | 🔄 | Type + new query (truncated) |
| GENERATE | ✨ | Answer preview (truncated, expandable) |

**Expandable Details:**
- Default: Compact single-line view
- Click to expand: Full content, doc list, etc.
- Failed grades auto-expand with reason highlighted

**Trace Panel Components:**
1. `TraceTimeline.vue` - Vertical flow container, orchestrates attempts
2. `AttemptGroup.vue` - Groups nodes by attempt number with collapsible header
3. `NodeTraceCard.vue` - Individual node card with expand/collapse
4. `TransformBadge.vue` - Shows transform type between attempts

---

## 4. Page Layout & UI Design

**Interactive Chat Mode:**
```
┌─────────────────────────────────────────────────────────────────────┐
│  Multi-Turn RAG 测试台                                               │
│  [Interactive Chat] [Single Query Analysis]                         │
├────────────────────────────────────┬────────────────────────────────┤
│  Session Selector                   │  Trace Timeline                │
│  ┌────────────────────────────┐    │  [Vertical trace flow]         │
│  │ Select: [Existing Sessions▼]│    │                                │
│  │ [Create Test Session]       │    │                                │
│  └────────────────────────────┘    │                                │
│                                    │                                │
│  Chat History                      │  Selected Node Details         │
│  ┌────────────────────────────┐    │  ┌────────────────────────────┐│
│  │ 👤 故宫在哪里?              │    │  │ Node: RETRIEVE            ││
│  │ 🤖 故宫位于北京中心...      │    │  │ Attempt: 2                ││
│  │ 👤 它是什么时候建的?        │    │  │ Query: 故宫建造历史年代   ││
│  │ 🤖 故宫始建于明永乐...      │    │  │ Docs: 5                   ││
│  └────────────────────────────┘    │  └────────────────────────────┘│
│                                    │                                │
│  Input                             │                                │
│  ┌────────────────────────────┐    │                                │
│  │ Type your message...       │    │                                │
│  └────────────────────────────┘    │                                │
│  [Rerank Config ▼] [Send]         │                                │
├────────────────────────────────────┴────────────────────────────────┤
│  Current Answer                                                     │
│  故宫始建于明永乐四年(1406年)，历时14年建成...                        │
│  Attempts: 2 | Relevance: 0.78                                      │
└─────────────────────────────────────────────────────────────────────┘
```

**Single Query Analysis Mode:**
```
┌─────────────────────────────────────────────────────────────────────┐
│  Multi-Turn RAG 测试台                                               │
│  [Interactive Chat] [Single Query Analysis]                         │
├────────────────────────────────────┬────────────────────────────────┤
│  Query Input                        │  Trace Timeline                │
│  ┌────────────────────────────┐    │  [Full timeline with all nodes]│
│  │ 故宫是什么时候建的?         │    │                                │
│  └────────────────────────────┘    │                                │
│                                    │                                │
│  Configuration                     │  Attempt Breakdown             │
│  ┌────────────────────────────┐    │  ┌────────────────────────────┐│
│  │ Max Attempts: [2]          │    │  │ ▼ Attempt 1                ││
│  │ Rerank Provider: [auto▼]   │    │  │   REWRITE → RETRIEVE →     ││
│  │ Session: [Select/Create]   │    │  │   GRADE (❌ 0.42)          ││
│  └────────────────────────────┘    │  │ ▼ Attempt 2                ││
│                                    │  │   TRANSFORM → RETRIEVE →   ││
│  [Run Analysis]                    │  │   GRADE (✅ 0.78) → GEN    ││
│                                    │  └────────────────────────────┘│
├────────────────────────────────────┴────────────────────────────────┤
│  Result                                                             │
│  Answer: 故宫始建于明永乐四年(1406年)...                              │
│  Attempts Used: 2 | Final Relevance: 0.78                           │
│  Transform Strategy: stepback                                       │
└─────────────────────────────────────────────────────────────────────┘
```

**Key UI Elements:**
- Tab switcher for modes (top)
- Session selector with create option (left panel top)
- Collapsible rerank configuration
- Real-time trace timeline updates during processing
- Color-coded node status (success/warning/error)
- Expandable node details on click

---

## 5. Error Handling & Edge Cases

**Error Scenarios:**

| Scenario | Handling |
|----------|----------|
| No existing sessions | Show "Create Test Session" prompt, disable session selector |
| Session creation fails | Show error toast, allow retry |
| API timeout (60s) | Show "Request timed out, using fallback" message, display fallback answer |
| API error (5xx) | Show error message in result panel, allow retry |
| No documents retrieved | Grade node shows "No docs" with relevance 0.0 |
| Max attempts reached | Show "Max attempts reached" badge, display best available answer |
| Transform failed | Show transform type with error icon, continue with original query |
| No chat history | Rewrite node shows original query unchanged |

**Edge Case UI States:**

```
┌─────────────────────────────────┐
│  ⚠️ No Sessions Available        │
│                                  │
│  [Create Test Session] to start  │
│  testing multi-turn RAG.         │
└─────────────────────────────────┘

┌─────────────────────────────────┐
│  ⏱️ Request Timed Out            │
│                                  │
│  Fallback answer used.           │
│  [Retry]                         │
└─────────────────────────────────┘

┌─────────────────────────────────┐
│  🔄 Max Attempts Reached         │
│                                  │
│  Best effort answer shown.       │
│  Final relevance: 0.35           │
└─────────────────────────────────┘
```

**Loading States:**
- Show spinner in trace panel during API call
- Progressive trace reveal as nodes complete (if streaming available)
- Disabled send button while request in flight

---

## 6. Testing Approach

**Frontend Testing:**
- Component tests with Vitest for key components:
  - `TraceTimeline.vue` - Verify node ordering, attempt grouping
  - `NodeTraceCard.vue` - Verify expand/collapse, status display
  - `SessionSelector.vue` - Verify session list, create flow

**Integration Testing:**
- Manual testing checklist:
  1. Create test session → verify session appears in selector
  2. Send message → verify trace timeline renders correctly
  3. Multi-turn conversation → verify history context affects rewrite
  4. Low relevance query → verify multiple attempts and transforms
  5. Error scenarios → verify error messages and retry buttons

**Test Data:**
- Use existing exhibits in database for realistic testing
- Test queries designed to trigger different behaviors:
  - Simple factual query (1 attempt, high relevance)
  - Ambiguous query requiring rewrite (multiple attempts)
  - Multi-turn follow-up (tests context injection)
