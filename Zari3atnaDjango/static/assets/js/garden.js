if ('IntersectionObserver' in window && !window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
  const observer = new IntersectionObserver((entries) => {
    for (const entry of entries) {
      if (!entry.isIntersecting) continue;
      entry.target.classList.add('revealed');
      observer.unobserve(entry.target);
    }
  }, { threshold: 0.12 });

  document.querySelectorAll('[data-reveal]').forEach((section) => observer.observe(section));
}

const planner = document.querySelector('[data-planner]');
if (planner) {
  const storageKey = 'zari3atna:planting-checklist';
  const tasks = Array.from(planner.querySelectorAll('input[type="checkbox"]'));
  const progress = document.querySelector('[data-planner-progress]');
  const storageNote = planner.querySelector('[data-planner-storage]');

  function updateProgress() {
    const checked = tasks.filter((task) => task.checked);
    progress.textContent = `${checked.length} of ${tasks.length} tasks complete`;
    return checked.map((task) => task.value);
  }

  try {
    const saved = JSON.parse(localStorage.getItem(storageKey));
    if (Array.isArray(saved)) {
      tasks.forEach((task) => { task.checked = saved.includes(task.value); });
    }
  } catch {
    // The checklist remains usable if browser storage is unavailable.
  }

  progress.hidden = false;
  updateProgress();
  planner.addEventListener('change', () => {
    const checked = updateProgress();
    try {
      localStorage.setItem(storageKey, JSON.stringify(checked));
      storageNote.textContent = 'Progress saved in this browser.';
    } catch {
      storageNote.textContent = 'Browser storage is unavailable. Progress lasts until you leave this page.';
    }
    storageNote.hidden = false;
  });
}

if (navigator.clipboard) {
  document.addEventListener('click', async (event) => {
    const link = event.target.closest('[data-copy-post]');
    if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    try {
      await navigator.clipboard.writeText(link.href);
      const status = link.closest('article').querySelector('[data-share-status]');
      status.textContent = 'Post link copied.';
      link.lastChild.textContent = ' Copied';
    } catch {
      window.location.assign(link.href);
    }
  });
}

const feedPosts = document.querySelector('[data-feed-posts]');
if (document.querySelector('[data-feed-action]') || feedPosts) {
  document.addEventListener('submit', async (event) => {
    const form = event.target.closest('[data-feed-action]');
    const button = event.submitter || form?.querySelector('button[type="submit"]');
    if (!form || !button) return;
    event.preventDefault();
    if (button.getAttribute('aria-busy') === 'true') return;
    button.setAttribute('aria-busy', 'true');
    const alert = form.closest('.feed-post, .gardener-card').querySelector('[data-feed-action-error]');
    alert.hidden = true;
    const body = new FormData(form);
    body.set('action', button.value);
    try {
      const response = await fetch(form.action, { method: 'POST', body, headers: { Accept: 'application/json' } });
      if (response.status === 401) {
        alert.textContent = 'Log in again to continue.';
        alert.hidden = false;
        return;
      }
      if (!response.ok) throw new Error('Post action failed');
      const state = await response.json();
      if (state.kind === 'follow') {
        document.querySelectorAll('[data-follow-author]').forEach((followButton) => {
          if (followButton.dataset.followAuthor !== String(state.author)) return;
          followButton.value = state.next_action;
          followButton.textContent = state.active ? 'Unfollow' : 'Follow';
        });
        return;
      }
      button.value = state.next_action;
      button.setAttribute('aria-pressed', String(state.active));
      const icon = button.querySelector('i');
      const iconName = state.kind === 'like' ? 'bi-heart' : 'bi-bookmark';
      icon.classList.toggle(iconName, !state.active);
      icon.classList.toggle(iconName + '-fill', state.active);
      const count = button.querySelector('[data-like-count]');
      if (count) count.textContent = state.count;
    } catch {
      alert.textContent = 'Couldn’t update this post. Please try again.';
      alert.hidden = false;
    } finally {
      button.removeAttribute('aria-busy');
    }
  });
}

const feedEnd = document.querySelector('[data-feed-end]');
if (feedPosts && feedEnd) {
  const status = document.querySelector('[data-feed-load-status]');
  const feedObserver = 'IntersectionObserver' in window
    ? new IntersectionObserver((entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) loadFeedPage(entry.target);
        }
      }, { rootMargin: '300px 0px' })
    : null;

  function watchNextPage() {
    const next = feedEnd.querySelector('[data-load-more]');
    if (next) feedObserver?.observe(next);
  }

  async function loadFeedPage(link) {
    if (link.getAttribute('aria-busy') === 'true') return;
    feedObserver?.unobserve(link);
    link.setAttribute('aria-busy', 'true');
    status.textContent = 'Loading more posts…';
    try {
      const response = await fetch(link.href);
      if (!response.ok) throw new Error('Feed request failed');
      const nextPage = new DOMParser().parseFromString(await response.text(), 'text/html');
      const nextPosts = nextPage.querySelector('[data-feed-posts]');
      const nextEnd = nextPage.querySelector('[data-feed-end]');
      if (!nextPosts || !nextEnd) throw new Error('Feed unavailable');
      const key = (item) => item.id || item.dataset.feedSuggestions;
      const existing = new Set(Array.from(feedPosts.children, key));
      const added = Array.from(nextPosts.children)
        .filter((item) => key(item) && !existing.has(key(item)));
      feedPosts.append(...added);
      const hadFocus = document.activeElement === link;
      feedEnd.replaceChildren(...nextEnd.children);
      if (hadFocus && added.length) {
        added[0].tabIndex = -1;
        added[0].focus({ preventScroll: true });
      } else if (hadFocus) {
        feedEnd.querySelector('a')?.focus({ preventScroll: true });
      }
      const postCount = added.filter((item) => item.classList.contains('feed-post')).length;
      status.textContent = postCount ? `${postCount} more posts loaded.` : 'No new posts on this page.';
      watchNextPage();
    } catch {
      status.textContent = 'Couldn’t load more posts. Please try again.';
    } finally {
      link.removeAttribute('aria-busy');
    }
  }

  feedEnd.addEventListener('click', (event) => {
    const link = event.target.closest('[data-load-more]');
    if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    loadFeedPage(link);
  });
  watchNextPage();
}

const notificationBell = document.querySelector('[data-notification-count]');
if (notificationBell) {
  const badge = notificationBell.querySelector('span');
  const chatBadges = document.querySelectorAll('[data-chat-badge]');
  async function refreshUnreadCount() {
    if (document.hidden) return;
    try {
      const response = await fetch(notificationBell.dataset.notificationCount);
      if (!response.ok) return;
      const { unread, chat_unread: chatUnread } = await response.json();
      badge.textContent = unread > 99 ? '99+' : String(unread);
      badge.hidden = unread === 0;
      notificationBell.setAttribute('aria-label', unread ? `Notifications, ${unread} unread` : 'Notifications');
      chatBadges.forEach((chatBadge) => {
        chatBadge.querySelector('span').hidden = !chatUnread;
        chatBadge.setAttribute('aria-label', chatUnread ? 'Chat, unread messages' : 'Chat');
      });
    } catch {
      // Keep the last known count when temporarily offline.
    }
  }
  window.setInterval(refreshUnreadCount, 30000);
  document.addEventListener('visibilitychange', refreshUnreadCount);
}

const chatMessages = document.querySelector('[data-chat-refresh]');
if (chatMessages) {
  chatMessages.scrollTop = chatMessages.scrollHeight;
  async function refreshChat() {
    if (document.hidden) return;
    try {
      const response = await fetch(chatMessages.dataset.chatRefresh);
      if (!response.ok) return;
      const next = new DOMParser().parseFromString(await response.text(), 'text/html').querySelector('[data-chat-messages]');
      if (!next || Number(next.dataset.lastMessage) <= Number(chatMessages.dataset.lastMessage)) return;
      const atBottom = chatMessages.scrollHeight - chatMessages.scrollTop - chatMessages.clientHeight < 55;
      const previousTop = chatMessages.scrollTop;
      chatMessages.replaceChildren(...next.children);
      chatMessages.dataset.lastMessage = next.dataset.lastMessage;
      chatMessages.scrollTop = atBottom ? chatMessages.scrollHeight : previousTop;
    } catch {
      // Leave the conversation visible when offline.
    }
  }
  window.setInterval(refreshChat, 8000);
}

if (document.querySelector('.phone-nav')) {
  let width = window.innerWidth;
  let fullHeight = window.innerHeight;
  function updatePhoneKeyboard() {
    if (width !== window.innerWidth) {
      width = window.innerWidth;
      fullHeight = window.innerHeight;
    }
    fullHeight = Math.max(fullHeight, window.innerHeight);
    const visibleHeight = window.visualViewport?.height ?? window.innerHeight;
    const editing = document.activeElement?.matches('textarea, input:not([type=checkbox], [type=radio], [type=file])');
    document.body.classList.toggle('phone-keyboard-open', Boolean(editing && fullHeight - visibleHeight > 120));
  }
  window.addEventListener('resize', updatePhoneKeyboard);
  window.visualViewport?.addEventListener('resize', updatePhoneKeyboard);
  document.addEventListener('focusin', updatePhoneKeyboard);
  document.addEventListener('focusout', () => requestAnimationFrame(updatePhoneKeyboard));
}

const postComposer = document.querySelector('[data-post-composer]');
if (postComposer) {
  const attachment = postComposer.elements.media;
  const label = postComposer.querySelector('[data-attachment-label]');
  const hint = postComposer.querySelector('[data-attachment-hint]');
  function updateAttachment() {
    const sprout = postComposer.elements.kind.value === 'sprout';
    attachment.accept = sprout ? '.mp4,.webm' : '.jpg,.jpeg,.png,.webp';
    attachment.required = sprout;
    label.textContent = sprout ? 'Video' : 'Photo (optional)';
    hint.textContent = sprout ? 'MP4 or WebM, up to 30 MB.' : 'JPEG, PNG, or WebP, up to 8 MB.';
  }
  postComposer.elements.kind.forEach((option) => option.addEventListener('change', updateAttachment));
  updateAttachment();
}
