export default function Footer() {
  return (
    <footer className="border-t">
      <div className="mx-auto max-w-6xl px-6 py-6 text-xs tracking-wide text-muted-foreground">
        © {new Date().getFullYear()} GetIn · Find people. Share experiences. Get involved.
      </div>
    </footer>
  )
}
