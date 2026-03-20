import React, { useRef, useEffect, useState } from 'react'
import { useStore } from '../store'
import './Canvas.css'

function Canvas() {
  const canvasRef = useRef(null)
  const containerRef = useRef(null)
  const [offset, setOffset] = useState({ x: 0, y: 0 })
  const [zoom, setZoom] = useState(1)
  const [isPanning, setIsPanning] = useState(false)
  const [panStart, setPanStart] = useState({ x: 0, y: 0 })

  const {
    drawEvents,
    selectedTool,
    strokeColor,
    strokeWidth,
    isDrawing,
    setIsDrawing,
    sendDrawEvent,
    sendCursor,
    cursors,
    users,
    userId,
  } = useStore()

  const [currentStroke, setCurrentStroke] = useState([])

  // Draw everything
  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas) return

    const ctx = canvas.getContext('2d')
    ctx.clearRect(0, 0, canvas.width, canvas.height)

    // Apply transform
    ctx.save()
    ctx.translate(offset.x, offset.y)
    ctx.scale(zoom, zoom)

    // Draw grid
    drawGrid(ctx, canvas.width, canvas.height, offset, zoom)

    // Draw all events
    drawEvents.forEach(event => {
      renderDrawEvent(ctx, event)
    })

    // Draw current stroke
    if (currentStroke.length > 0) {
      ctx.strokeStyle = strokeColor
      ctx.lineWidth = strokeWidth
      ctx.lineCap = 'round'
      ctx.lineJoin = 'round'

      ctx.beginPath()
      currentStroke.forEach((point, i) => {
        if (i === 0) ctx.moveTo(point.x, point.y)
        else ctx.lineTo(point.x, point.y)
      })
      ctx.stroke()
    }

    ctx.restore()

    // Draw cursors (not transformed)
    Object.entries(cursors).forEach(([uid, pos]) => {
      if (!pos || uid === userId) return
      
      const user = users.find(u => u.id === uid)
      if (!user) return

      const screenX = pos.x * zoom + offset.x
      const screenY = pos.y * zoom + offset.y

      ctx.fillStyle = user.color
      ctx.beginPath()
      ctx.arc(screenX, screenY, 4, 0, Math.PI * 2)
      ctx.fill()

      ctx.fillStyle = user.color
      ctx.font = '12px sans-serif'
      ctx.fillText(user.name, screenX + 8, screenY - 8)
    })
  }, [drawEvents, currentStroke, offset, zoom, cursors, users, userId, strokeColor, strokeWidth])

  // Mouse handlers
  const getCanvasPoint = (e) => {
    const rect = canvasRef.current.getBoundingClientRect()
    return {
      x: (e.clientX - rect.left - offset.x) / zoom,
      y: (e.clientY - rect.top - offset.y) / zoom,
    }
  }

  const handleMouseDown = (e) => {
    if (e.button === 1 || e.button === 2 || selectedTool === 'pan') {
      // Middle click or right click = pan
      setIsPanning(true)
      setPanStart({ x: e.clientX - offset.x, y: e.clientY - offset.y })
      e.preventDefault()
      return
    }

    if (selectedTool === 'pen') {
      setIsDrawing(true)
      const point = getCanvasPoint(e)
      setCurrentStroke([point])
    }
  }

  const handleMouseMove = (e) => {
    const point = getCanvasPoint(e)
    sendCursor(point)

    if (isPanning) {
      setOffset({
        x: e.clientX - panStart.x,
        y: e.clientY - panStart.y,
      })
      return
    }

    if (isDrawing && selectedTool === 'pen') {
      setCurrentStroke(prev => [...prev, point])
    }
  }

  const handleMouseUp = (e) => {
    if (isPanning) {
      setIsPanning(false)
      return
    }

    if (isDrawing && selectedTool === 'pen' && currentStroke.length > 1) {
      // Send stroke to server
      sendDrawEvent('stroke', {
        points: currentStroke,
        color: strokeColor,
        width: strokeWidth,
      })
      setCurrentStroke([])
      setIsDrawing(false)
    }
  }

  const handleWheel = (e) => {
    e.preventDefault()
    const delta = e.deltaY > 0 ? 0.9 : 1.1
    const newZoom = Math.max(0.1, Math.min(5, zoom * delta))
    
    // Zoom towards cursor
    const rect = canvasRef.current.getBoundingClientRect()
    const mouseX = e.clientX - rect.left
    const mouseY = e.clientY - rect.top
    
    const worldX = (mouseX - offset.x) / zoom
    const worldY = (mouseY - offset.y) / zoom
    
    setOffset({
      x: mouseX - worldX * newZoom,
      y: mouseY - worldY * newZoom,
    })
    setZoom(newZoom)
  }

  // Resize canvas
  useEffect(() => {
    const canvas = canvasRef.current
    const container = containerRef.current
    if (!canvas || !container) return

    const resize = () => {
      canvas.width = container.clientWidth
      canvas.height = container.clientHeight
    }

    resize()
    window.addEventListener('resize', resize)
    return () => window.removeEventListener('resize', resize)
  }, [])

  return (
    <div ref={containerRef} className="canvas-container">
      <canvas
        ref={canvasRef}
        className="canvas"
        onMouseDown={handleMouseDown}
        onMouseMove={handleMouseMove}
        onMouseUp={handleMouseUp}
        onMouseLeave={handleMouseUp}
        onWheel={handleWheel}
        onContextMenu={(e) => e.preventDefault()}
      />
      <div className="zoom-indicator">{Math.round(zoom * 100)}%</div>
    </div>
  )
}

function drawGrid(ctx, width, height, offset, zoom) {
  const gridSize = 50 * zoom
  const startX = Math.floor(-offset.x / gridSize) * gridSize
  const startY = Math.floor(-offset.y / gridSize) * gridSize

  ctx.strokeStyle = '#334155'
  ctx.lineWidth = 1

  for (let x = startX; x < width; x += gridSize) {
    ctx.beginPath()
    ctx.moveTo(x, 0)
    ctx.lineTo(x, height)
    ctx.stroke()
  }

  for (let y = startY; y < height; y += gridSize) {
    ctx.beginPath()
    ctx.moveTo(0, y)
    ctx.lineTo(width, y)
    ctx.stroke()
  }
}

function renderDrawEvent(ctx, event) {
  const { event_type, data } = event

  switch (event_type) {
    case 'stroke':
      ctx.strokeStyle = data.color
      ctx.lineWidth = data.width
      ctx.lineCap = 'round'
      ctx.lineJoin = 'round'

      ctx.beginPath()
      data.points.forEach((point, i) => {
        if (i === 0) ctx.moveTo(point.x, point.y)
        else ctx.lineTo(point.x, point.y)
      })
      ctx.stroke()
      break

    case 'text':
      ctx.fillStyle = data.color
      ctx.font = `${data.size}px sans-serif`
      ctx.fillText(data.text, data.x, data.y)
      break

    default:
      console.log('Unknown event type:', event_type)
  }
}

export default Canvas
