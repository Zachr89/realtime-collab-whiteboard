import { create } from 'zustand'

const WS_URL = import.meta.env.DEV 
  ? 'ws://localhost:8000/ws'
  : `wss://${window.location.host}/ws`

export const useStore = create((set, get) => ({
  // Connection state
  ws: null,
  connected: false,
  roomId: null,
  userId: null,
  userName: null,
  userColor: '#3B82F6',

  // Room state
  users: [],
  drawEvents: [],
  cursors: {},
  chatMessages: [],

  // Tool state
  selectedTool: 'pen',
  strokeColor: '#000000',
  strokeWidth: 2,
  isDrawing: false,

  // Actions
  createRoom: async (roomName) => {
    const response = await fetch('/api/rooms', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name: roomName }),
    })
    const data = await response.json()
    return data.room_id
  },

  joinRoom: async (roomId, userName, color) => {
    const userId = crypto.randomUUID()
    
    const ws = new WebSocket(`${WS_URL}/${roomId}`)
    
    ws.onopen = () => {
      console.log('WebSocket connected')
      
      // Send join message
      ws.send(JSON.stringify({
        type: 'join',
        user_id: userId,
        name: userName,
        color: color,
      }))
      
      set({ 
        ws, 
        connected: true, 
        roomId, 
        userId, 
        userName,
        userColor: color,
      })
    }

    ws.onmessage = (event) => {
      const data = JSON.parse(event.data)
      get().handleMessage(data)
    }

    ws.onerror = (error) => {
      console.error('WebSocket error:', error)
    }

    ws.onclose = () => {
      console.log('WebSocket disconnected')
      set({ connected: false, ws: null })
    }
  },

  handleMessage: (data) => {
    const { type } = data

    switch (type) {
      case 'init':
        set({ 
          users: data.room.users,
          drawEvents: data.history,
        })
        break

      case 'user_joined':
        set(state => ({
          users: [...state.users, data.user],
        }))
        break

      case 'user_left':
        set(state => ({
          users: state.users.filter(u => u.id !== data.user_id),
          cursors: { ...state.cursors, [data.user_id]: undefined },
        }))
        break

      case 'draw':
        set(state => ({
          drawEvents: [...state.drawEvents, data.event],
        }))
        break

      case 'cursor':
        set(state => ({
          cursors: { ...state.cursors, [data.user_id]: data.position },
        }))
        break

      case 'clear':
        set({ drawEvents: [] })
        break

      case 'undo':
        set(state => ({
          drawEvents: state.drawEvents.filter(e => e.id !== data.event_id),
        }))
        break

      case 'chat':
        set(state => ({
          chatMessages: [...state.chatMessages, {
            userId: data.user_id,
            userName: data.user_name,
            message: data.message,
            timestamp: data.timestamp,
          }],
        }))
        break

      default:
        console.log('Unknown message type:', type)
    }
  },

  sendMessage: (message) => {
    const { ws, connected } = get()
    if (connected && ws) {
      ws.send(JSON.stringify(message))
    }
  },

  setTool: (tool) => set({ selectedTool: tool }),
  setStrokeColor: (color) => set({ strokeColor: color }),
  setStrokeWidth: (width) => set({ strokeWidth: width }),
  setIsDrawing: (isDrawing) => set({ isDrawing }),

  sendDrawEvent: (eventType, data) => {
    get().sendMessage({
      type: 'draw',
      event_type: eventType,
      data,
    })
  },

  sendCursor: (position) => {
    get().sendMessage({
      type: 'cursor',
      position,
    })
  },

  sendChat: (message) => {
    get().sendMessage({
      type: 'chat',
      message,
    })
  },

  clearCanvas: () => {
    get().sendMessage({ type: 'clear' })
  },

  undo: () => {
    get().sendMessage({ type: 'undo' })
  },
}))
