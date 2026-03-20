import React from 'react'
import { useStore } from '../store'
import './Toolbar.css'

function Toolbar() {
  const {
    selectedTool,
    strokeColor,
    strokeWidth,
    setTool,
    setStrokeColor,
    setStrokeWidth,
    clearCanvas,
    undo,
  } = useStore()

  const tools = [
    { id: 'pen', icon: '✏️', label: 'Pen' },
    { id: 'eraser', icon: '🧹', label: 'Eraser' },
    { id: 'text', icon: '📝', label: 'Text' },
    { id: 'shapes', icon: '▢', label: 'Shapes' },
    { id: 'pan', icon: '✋', label: 'Pan' },
  ]

  const colors = [
    '#000000', '#ef4444', '#f97316', '#eab308', 
    '#22c55e', '#3b82f6', '#8b5cf6', '#ec4899'
  ]

  const widths = [1, 2, 4, 8, 16]

  return (
    <div className="toolbar">
      <div className="tool-section">
        <div className="tool-group">
          {tools.map(tool => (
            <button
              key={tool.id}
              className={`tool-btn ${selectedTool === tool.id ? 'active' : ''}`}
              onClick={() => setTool(tool.id)}
              title={tool.label}
            >
              {tool.icon}
            </button>
          ))}
        </div>

        <div className="divider" />

        <div className="tool-group">
          <label className="label">Color</label>
          <div className="color-palette">
            {colors.map(color => (
              <button
                key={color}
                className={`color-btn ${strokeColor === color ? 'active' : ''}`}
                style={{ background: color }}
                onClick={() => setStrokeColor(color)}
              />
            ))}
          </div>
        </div>

        <div className="divider" />

        <div className="tool-group">
          <label className="label">Width</label>
          <div className="width-selector">
            {widths.map(width => (
              <button
                key={width}
                className={`width-btn ${strokeWidth === width ? 'active' : ''}`}
                onClick={() => setStrokeWidth(width)}
              >
                <div 
                  className="width-indicator"
                  style={{ 
                    width: `${width * 2}px`, 
                    height: `${width * 2}px`,
                    background: strokeColor,
                  }}
                />
              </button>
            ))}
          </div>
        </div>

        <div className="divider" />

        <div className="tool-group">
          <button className="action-btn" onClick={undo} title="Undo (Ctrl+Z)">
            ↶ Undo
          </button>
          <button className="action-btn danger" onClick={clearCanvas} title="Clear canvas">
            🗑️ Clear
          </button>
        </div>
      </div>
    </div>
  )
}

export default Toolbar
