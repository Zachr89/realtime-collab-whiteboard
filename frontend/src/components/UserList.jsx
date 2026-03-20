import React from 'react'
import { useStore } from '../store'
import './UserList.css'

function UserList() {
  const { users } = useStore()

  return (
    <div className="user-list">
      <h3 className="section-title">Active Users ({users.length})</h3>
      <div className="users">
        {users.map(user => (
          <div key={user.id} className="user">
            <div 
              className="user-avatar"
              style={{ background: user.color }}
            >
              {user.name[0].toUpperCase()}
            </div>
            <span className="user-name">{user.name}</span>
          </div>
        ))}
      </div>
    </div>
  )
}

export default UserList
