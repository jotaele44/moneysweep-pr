import { createElement, Fragment } from 'react'

export default function DashboardBrand({ brandMark, brandCopyClass, onHome }) {
  return createElement(Fragment, null,
    createElement('button', {
      type: 'button', 'data-prii-home': '', 'aria-label': 'Home', title: 'Home',
      className: 'grid h-11 w-11 shrink-0 place-items-center rounded-md focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-current',
      onClick: onHome,
    }, createElement('img', { src: brandMark, alt: '', 'aria-hidden': true, className: 'h-6 w-6 rounded-md' })),
    createElement('div', { className: brandCopyClass },
      createElement('h1', { className: 'text-sm font-semibold leading-none text-foreground' }, 'MoneySweep'),
      createElement('p', { className: 'mt-0.5 text-[11px] text-muted-foreground' }, 'Puerto Rico public-money contracts, entities, campaign finance & certified ownership'),
    ),
  )
}
