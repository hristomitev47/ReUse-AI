import { MotionConfig } from 'motion/react'
import ApplySection from '../site/ApplySection'
import DownloadSection from '../site/DownloadSection'
import Features from '../site/Features'
import Hero from '../site/Hero'
import Showcase from '../site/Showcase'

export default function Home() {
  return (
    <MotionConfig reducedMotion="user">
      <Hero />
      <Features />
      <Showcase />
      <DownloadSection />
      <ApplySection />
    </MotionConfig>
  )
}
