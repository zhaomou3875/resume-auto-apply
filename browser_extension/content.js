(function () {
  if (window.__resumeAutoApplyRunning) return;
  window.__resumeAutoApplyRunning = true;

  function setNativeValue(el, value) {
    if (value === undefined || value === null || value === "") return false;
    const strVal = String(value);
    const tag = el.tagName.toLowerCase();

    if (tag === "select") {
      const options = Array.from(el.options || []);
      const match = options.find(
        (opt) =>
          opt.text.trim() === strVal ||
          opt.value.trim() === strVal ||
          opt.text.includes(strVal) ||
          strVal.includes(opt.text.trim())
      );
      if (!match) return false;
      el.value = match.value;
      el.dispatchEvent(new Event("change", { bubbles: true }));
      return true;
    }

    const proto =
      tag === "textarea"
        ? window.HTMLTextAreaElement.prototype
        : window.HTMLInputElement.prototype;
    const descriptor = Object.getOwnPropertyDescriptor(proto, "value");
    if (descriptor && descriptor.set) {
      descriptor.set.call(el, strVal);
    } else {
      el.value = strVal;
    }
    el.dispatchEvent(new Event("input", { bubbles: true }));
    el.dispatchEvent(new Event("change", { bubbles: true }));
    el.dispatchEvent(new Event("blur", { bubbles: true }));
    return true;
  }

  function isVisible(el) {
    if (el.disabled || el.readOnly) return false;
    const type = (el.getAttribute("type") || "").toLowerCase();
    if (["hidden", "file", "submit", "button", "reset", "image", "checkbox", "radio"].includes(type)) {
      return false;
    }
    const style = window.getComputedStyle(el);
    if (style.display === "none" || style.visibility === "hidden") return false;
    const rect = el.getBoundingClientRect();
    return rect.width > 0 && rect.height > 0;
  }

  function getFieldHintText(el) {
    const parts = [
      el.getAttribute("placeholder"),
      el.getAttribute("aria-label"),
      el.getAttribute("name"),
      el.getAttribute("id"),
      el.getAttribute("data-field"),
    ];

    if (el.id) {
      const lbl = document.querySelector(`label[for="${CSS.escape(el.id)}"]`);
      if (lbl) parts.push(lbl.innerText);
    }
    const parentLabel = el.closest("label");
    if (parentLabel) parts.push(parentLabel.innerText);

    // Check common ATS form item wrapper labels (Ant Design / ElementUI / Moka / Feishu / Beisen)
    let cur = el.parentElement;
    for (let depth = 0; depth < 4 && cur; depth++, cur = cur.parentElement) {
      const labelEl = cur.querySelector(
        "label, .ant-form-item-label, .el-form-item__label, [class*='label'], [class*='title']"
      );
      if (labelEl && labelEl !== el && labelEl.innerText && labelEl.innerText.length < 40) {
        parts.push(labelEl.innerText);
        break;
      }
      if (cur.previousElementSibling && cur.previousElementSibling.innerText && cur.previousElementSibling.innerText.length < 40) {
        parts.push(cur.previousElementSibling.innerText);
      }
    }
    return parts.filter(Boolean).join(" ").toLowerCase();
  }

  function buildFieldMatchers(profile) {
    const b = profile.basic || {};
    const prefs = profile.job_preferences || {};
    const edu = (profile.education && profile.education[0]) || {};
    const intern = (profile.internships && profile.internships[0]) || {};
    const proj = (profile.projects && profile.projects[0]) || {};
    const en = profile.english || {};
    const links = profile.links || {};
    const em = b.emergency_contact || {};

    return [
      { keys: ["紧急联系人姓名", "emergency name"], val: em.name },
      { keys: ["紧急联系人电话", "紧急联系人手机", "emergency phone"], val: em.phone },
      { keys: ["紧急联系人关系", "与本人关系"], val: em.relation },
      { keys: ["身份证", "证件号", "证件号码", "id_number", "idcard"], val: b.id_number },
      { keys: ["手机号", "手机号码", "联系电话", "mobile", "phone", "tel"], val: b.phone },
      { keys: ["邮箱", "电子邮箱", "email", "e-mail"], val: b.email },
      { keys: ["姓名", "真实姓名", "中文名", "full name", "your name"], val: b.name },
      { keys: ["性别", "gender", "sex"], val: b.gender },
      { keys: ["出生日期", "生日", "birthday", "birth"], val: b.birthday },
      { keys: ["政治面貌", "political"], val: b.political_status },
      { keys: ["籍贯", "生源地", "户籍", "hometown"], val: b.hometown },
      { keys: ["现居", "目前所在城市", "current city"], val: b.current_city },
      { keys: ["民族", "ethnicity"], val: b.ethnicity },
      { keys: ["学校", "毕业院校", "就读学校", "university", "school", "college"], val: edu.school },
      { keys: ["专业", "所学专业", "major"], val: edu.major },
      { keys: ["学历", "学位", "degree", "education"], val: edu.degree },
      { keys: ["gpa", "绩点", "成绩排名"], val: edu.gpa },
      { keys: ["入学时间", "开始时间", "start_date"], val: edu.start_date },
      { keys: ["毕业时间", "结束时间", "graduation", "end_date"], val: edu.end_date },
      { keys: ["四级", "cet4", "cet-4"], val: en.cet4_score },
      { keys: ["六级", "cet6", "cet-6"], val: en.cet6_score },
      { keys: ["意向岗位", "期望职位", "申请职位", "target_role"], val: (prefs.target_roles || [])[0] },
      { keys: ["期望城市", "意向工作地点", "工作地点", "expected_city"], val: (prefs.expected_cities || [])[0] },
      { keys: ["期望薪资", "期望月薪", "salary"], val: prefs.expected_salary },
      { keys: ["到岗时间", "实习时长", "available"], val: prefs.available_date },
      { keys: ["实习公司", "公司名称", "单位名称"], val: intern.company },
      { keys: ["实习职位", "担任职位", "岗位名称"], val: intern.role },
      { keys: ["工作内容", "实习描述", "工作职责"], val: intern.description },
      { keys: ["项目名称", "project name"], val: proj.name },
      { keys: ["项目描述", "项目职责", "项目介绍"], val: proj.description },
      { keys: ["技能", "专业技能", "skills"], val: (profile.skills || []).join(", ") },
      { keys: ["github"], val: links.github },
      { keys: ["个人主页", "作品集", "portfolio", "blog"], val: links.portfolio || links.blog },
      { keys: ["自我评价", "个人优势", "个人简介", "个人总结", "self_evaluation"], val: profile.self_evaluation },
    ];
  }

  function showToast(msg) {
    const old = document.getElementById("__resume_auto_apply_toast");
    if (old) old.remove();
    const box = document.createElement("div");
    box.id = "__resume_auto_apply_toast";
    box.textContent = msg;
    Object.assign(box.style, {
      position: "fixed", right: "20px", bottom: "20px", zIndex: "2147483647",
      background: "#0f172a", color: "#fff", padding: "12px 16px",
      borderRadius: "10px", fontSize: "13px", fontFamily: "sans-serif",
      boxShadow: "0 6px 20px rgba(0,0,0,0.25)",
    });
    document.body.appendChild(box);
    setTimeout(() => box.remove(), 4500);
  }

  window.__fillResumeFields = function (profile) {
    const matchers = buildFieldMatchers(profile);
    const elements = Array.from(document.querySelectorAll("input, textarea, select")).filter(isVisible);
    let filledCount = 0;
    const filledLabels = [];

    for (const el of elements) {
      // Skip if user already typed something manually
      if (el.tagName.toLowerCase() !== "select" && el.value && el.value.trim().length > 0) {
        continue;
      }
      const hint = getFieldHintText(el);
      if (!hint) continue;

      // Avoid filling verification codes or passwords
      if (/(验证码|sms|captcha|otp|密码|password)/.test(hint)) continue;

      for (const rule of matchers) {
        if (!rule.val) continue;
        const matchedKey = rule.keys.find((k) => hint.includes(k));
        if (matchedKey) {
          if (setNativeValue(el, rule.val)) {
            el.style.outline = "2px solid #10b981";
            el.style.backgroundColor = "#f0fdf4";
            filledCount++;
            filledLabels.push(matchedKey);
          }
          break;
        }
      }
    }

    const msg =
      filledCount > 0
        ? `Resume Auto-Apply：已自动填充 ${filledCount} 个字段，请核对下拉联想项并上传 PDF 简历后提交。`
        : "Resume Auto-Apply：当前页面未检测到可匹配的空表单字段（可能需先登录或展开表单）。";
    showToast(msg);
    return { filledCount, filledLabels };
  };
})();
