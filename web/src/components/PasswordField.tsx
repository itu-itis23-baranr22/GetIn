import { Eye, EyeOff } from 'lucide-react'
import { useState, type ComponentProps } from 'react'
import TextField from '@/components/TextField'

type PasswordFieldProps = Omit<ComponentProps<typeof TextField>, 'type' | 'adornment'>

/** Şifre alanı: sağdaki düğme şifreyi gösterir/gizler, yazım hatası görülebilsin diye. */
export default function PasswordField(props: PasswordFieldProps) {
  const [visible, setVisible] = useState(false)
  const label = visible ? 'Hide password' : 'Show password'

  return (
    <TextField
      {...props}
      type={visible ? 'text' : 'password'}
      adornment={
        <button
          type="button"
          onClick={() => setVisible((current) => !current)}
          aria-label={label}
          aria-pressed={visible}
          title={label}
          className="grid size-9 place-items-center rounded-full text-muted-foreground outline-none hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring [&_svg]:size-4"
        >
          {visible ? <EyeOff aria-hidden /> : <Eye aria-hidden />}
        </button>
      }
    />
  )
}
