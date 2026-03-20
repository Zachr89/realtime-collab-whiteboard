import React, { useState, useEffect } from 'react'
import { useStore } from './store'
import Canvas from './components/Canvas'
import Toolbar from './components/Toolbar'
import UserList from './components/UserList'
import Chat from './components/Chat'
import JoinModal from './components/JoinModal'
import './App.css'

function App() {
  const { connected, roomId, joinRoom, createRoom } = useStore()
  const [showJoinModal, setShowJoinModal] = useState(true)

  const handleJoin = async (roomId, userName, color) => {
    await joinRoom(roomId, userName, color)
    setShowJoinModal(false)
  }

  const handleCreate = async (roomName, userName, color) => {
    const newRoomId = await createRoom(roomName)
    await joinRoom(newRoomId, userName, color)
    setShowJoinModal(false)
  }

  if (showJoinModal) {
    return <JoinModal onJoin={handleJoin} onCreate={handleCreate} />
  }

  return (
    <div className="app">
      <header className="header">
        <h1>🎨 Realtime Collab Whiteboard</h1>
        <div className="status">
          <span className={`indicator ${connected ? 'connected' : 'disconnected'}`} />
          {connected ? 'Connected' : 'Connecting...'}
        </div>
      </header>

      <div className="workspace">
        <Toolbar />
        
        <div className="main">
          <Canvas />
        </div>

        <aside className="sidebar">
          <UserList />
          <Chat />
        </aside>
      </div>
    </div>
  )
}

export default App
