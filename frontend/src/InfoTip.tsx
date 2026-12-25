import { useEffect, useId, useRef, useState, type CSSProperties, type ReactNode } from 'react'

const WIDTH = 320 // matches .tip in styles.css

// An "i" button. The text shows while the mouse is over it, or after a click
// until the user clicks the icon again, clicks elsewhere or presses Escape.
export function InfoTip({ label, text }: { label: string; text: ReactNode }) {
  const [hovered, setHovered] = useState(false)
  const [clicked, setClicked] = useState(false)
  const [position, setPosition] = useState<CSSProperties>({})
  const wrapper = useRef<HTMLSpanElement>(null)
  const id = useId()
  const open = hovered || clicked

  // Placed relative to the window, so the table cannot cut it off.
  function place() {
    const icon = wrapper.current!.getBoundingClientRect()
    const left = Math.max(8, Math.min(icon.left, window.innerWidth - WIDTH - 8))
    const roomBelow = window.innerHeight - icon.bottom > 150
    setPosition(
      roomBelow ? { left, top: icon.bottom } : { left, bottom: window.innerHeight - icon.top },
    )
  }

  useEffect(() => {
    if (!open) return
    const close = () => {
      setHovered(false)
      setClicked(false)
    }
    const onPointerDown = (event: PointerEvent) => {
      if (!wrapper.current!.contains(event.target as Node)) close()
    }
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') close()
    }
    document.addEventListener('pointerdown', onPointerDown)
    document.addEventListener('keydown', onKeyDown)
    window.addEventListener('scroll', place, true) // stay next to the icon
    return () => {
      document.removeEventListener('pointerdown', onPointerDown)
      document.removeEventListener('keydown', onKeyDown)
      window.removeEventListener('scroll', place, true)
    }
  }, [open])

  return (
    <span
      className="info"
      ref={wrapper}
      onMouseEnter={() => {
        place()
        setHovered(true)
      }}
      onMouseLeave={() => setHovered(false)}
      // So that using the icon does not also open the rule's rows.
      onClick={(event) => event.stopPropagation()}
    >
      <button
        type="button"
        aria-label={label}
        aria-describedby={open ? id : undefined}
        onClick={() => {
          place()
          setClicked(!clicked)
          if (clicked) setHovered(false)
        }}
      >
        i
      </button>
      {open && (
        <span role="tooltip" id={id} className="tip" style={position}>
          {text}
        </span>
      )}
    </span>
  )
}
