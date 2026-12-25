/** A Not run message as the screen shows it: "Blocked by SF04 (Wrong data type)". The saved
 *  message, which says how many values were skipped, is not changed. */
export function blockedBy(message: string): string {
  const m = message.match(/blocked by (\S+ \(.*\))$/)
  return m ? `Blocked by ${m[1]}` : message
}
