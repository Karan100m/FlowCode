import { motion, AnimatePresence } from "framer-motion";

/**
 * Animated value transition: when `value` changes, the old text slides up and
 * out while the new text slides up from below. Used inside variable cards so
 * updates feel like a flip rather than a snap.
 */
export default function ValueFlip({ value, className = "" }) {
  return (
    <span className={`relative inline-block overflow-hidden align-baseline ${className}`} style={{ minWidth: 8 }}>
      <AnimatePresence mode="popLayout" initial={false}>
        <motion.span key={String(value)}
          initial={{ y: 12, opacity: 0 }}
          animate={{ y: 0, opacity: 1 }}
          exit={{ y: -12, opacity: 0 }}
          transition={{ type: "spring", stiffness: 480, damping: 32, mass: 0.5 }}
          className="inline-block"
        >
          {String(value)}
        </motion.span>
      </AnimatePresence>
    </span>
  );
}
